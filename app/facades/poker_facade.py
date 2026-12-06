from secrets import SystemRandom

from flask import g
from werkzeug.security import generate_password_hash

from app.database import get_db
from app.models.poker_model import PokerModel
from app.proxies.mao_jogador import AcessoNegadoError, MaoJogadorProxy
from app.states.etapas_mao import (
    EtapaEncerradaError,
    MesaComunitaria,
    baralho_restante,
    obter_etapa,
)
from app.strategies.apuracao import criar_apuracao_padrao
from app.strategies.mao import NAIPES, VALORES_CARTAS, Carta


MINIMO_JOGADORES = 2
CARTAS_POR_JOGADOR = 2
# Nome da regra de apuração aceita em ``?estrategia=`` (avaliação de pôquer).
APURACAO_POKER = "poker"
# A modalidade adotada tem uma única rodada por partida.
RODADA_UNICA = 1


class PokerFacadeError(Exception):
    """Erro de regra de negócio com código HTTP associado."""

    def __init__(self, mensagem, status_code):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status_code = status_code


class PokerFacade:
    """Ponto único de acesso das rotas ao modelo do pôquer."""

    def __init__(self, model=None, apuracao=None, embaralhar=None):
        self.model = model or PokerModel(get_db())
        self.apuracao = apuracao or criar_apuracao_padrao()
        # Embaralha a lista no lugar; os testes injetam uma função determinística.
        self.embaralhar = embaralhar or SystemRandom().shuffle

    def cadastrar_jogador(self, nome, email, senha):
        if self.model.buscar_jogador_por_email(email):
            raise PokerFacadeError("E-mail já cadastrado.", 409)
        senha_hash = generate_password_hash(senha)
        return self.model.criar_jogador(nome, email, senha_hash)

    def listar_partidas_abertas(self):
        return [
            {
                "id": linha["id"],
                "nome": linha["nome"],
                "participantes": linha["participantes"],
                "capacidade": linha["capacidade"],
            }
            for linha in self.model.listar_partidas_abertas()
        ]

    def entrar_partida(self, partida_id, jogador_id):
        self.model.connection.execute("BEGIN IMMEDIATE")
        try:
            partida = self.model.buscar_partida(partida_id)
            if partida is None:
                raise PokerFacadeError("Partida não encontrada.", 404)
            if not self.model.jogador_existe(jogador_id):
                raise PokerFacadeError("Jogador não encontrado.", 404)
            if self.model.jogador_participa(partida_id, jogador_id):
                raise PokerFacadeError("Jogador já participa desta partida.", 409)
            if partida["status"] != "aberta":
                raise PokerFacadeError(
                    "Não é possível entrar em uma partida que não está aberta.", 409
                )
            if partida["participantes"] >= partida["capacidade"]:
                raise PokerFacadeError("A partida está lotada.", 409)

            self.model.adicionar_participante(partida_id, jogador_id)
            self.model.commit()
            return {
                "idPartida": partida_id,
                "idJogador": jogador_id,
                "participantes": partida["participantes"] + 1,
            }
        except PokerFacadeError:
            self.model.rollback()
            raise

    def iniciar_partida(self, partida_id, jogador_id):
        self.model.connection.execute("BEGIN IMMEDIATE")
        try:
            partida = self.model.buscar_partida(partida_id)
            if partida is None:
                raise PokerFacadeError("Partida não encontrada.", 404)
            if not self.model.jogador_existe(jogador_id):
                raise PokerFacadeError("Jogador não encontrado.", 404)
            if partida["responsavel_id"] is None:
                raise PokerFacadeError(
                    "A partida ainda não possui um responsável.", 409
                )
            if partida["responsavel_id"] != jogador_id:
                raise PokerFacadeError(
                    "Somente o responsável pela partida pode iniciá-la.", 403
                )
            if partida["status"] != "aberta":
                raise PokerFacadeError(
                    "Não é possível iniciar uma partida que não está aberta.", 409
                )

            jogadores = self.model.listar_participantes(partida_id)
            if len(jogadores) < MINIMO_JOGADORES:
                raise PokerFacadeError(
                    f"A partida precisa de pelo menos {MINIMO_JOGADORES} "
                    "jogadores para iniciar.",
                    409,
                )

            baralho = [
                (valor, naipe)
                for naipe in NAIPES
                for valor in VALORES_CARTAS
            ]
            self.embaralhar(baralho)
            for jogador in jogadores:
                for posicao in range(1, CARTAS_POR_JOGADOR + 1):
                    valor, naipe = baralho.pop()
                    self.model.salvar_carta(
                        partida_id, jogador["jogador_id"], valor, naipe, posicao
                    )

            self.model.iniciar_partida(partida_id, len(jogadores))
            self.model.commit()
            return {
                "idPartida": partida_id,
                "status": "em_andamento",
                "participantes": len(jogadores),
                "cartasPorJogador": CARTAS_POR_JOGADOR,
            }
        except PokerFacadeError:
            self.model.rollback()
            raise

    def finalizar_partida(self, partida_id, nome_estrategia=None):
        if nome_estrategia not in (None, APURACAO_POKER):
            raise PokerFacadeError("Estratégia de pontuação inválida.", 400)

        self.model.connection.execute("BEGIN IMMEDIATE")
        try:
            partida = self.model.buscar_partida(partida_id)
            if partida is None:
                raise PokerFacadeError("Partida não encontrada.", 404)
            if partida["status"] != "em_andamento":
                raise PokerFacadeError(
                    "Somente partidas em andamento podem ser finalizadas.", 409
                )

            registros = self.model.listar_cartas_da_partida(partida_id)
            cartas_por_jogador = {}
            nomes = {}
            try:
                for registro in registros:
                    cartas_por_jogador.setdefault(registro["jogador_id"], []).append(
                        Carta(registro["valor"], registro["naipe"])
                    )
                    nomes[registro["jogador_id"]] = registro["nome"]
                cartas_mesa = [
                    Carta(registro["valor"], registro["naipe"])
                    for registro in self.model.listar_cartas_mesa(partida_id)
                ]
            except ValueError as erro:
                raise PokerFacadeError(
                    "A rodada contém uma carta inválida.", 409
                ) from erro

            participantes = self.model.listar_participantes(partida_id)
            ids_participantes = {item["jogador_id"] for item in participantes}
            if (
                len(ids_participantes) < MINIMO_JOGADORES
                or set(cartas_por_jogador) != ids_participantes
                or any(
                    len(cartas_por_jogador[jogador_id]) != CARTAS_POR_JOGADOR
                    for jogador_id in ids_participantes
                )
            ):
                raise PokerFacadeError(
                    "A rodada não possui duas cartas válidas por participante.", 409
                )

            # US23 e US24: cada jogador combina as 2 cartas privadas com as da mesa.
            apuracao = self.apuracao.apurar({
                jogador_id: cartas + cartas_mesa
                for jogador_id, cartas in cartas_por_jogador.items()
            })
            # "pontos" passa a ser a força da combinação (1 = carta alta ... 10 = royal flush).
            pontuacoes = {
                jogador_id: mao.categoria.forca
                for jogador_id, mao in apuracao.maos.items()
            }
            self.model.salvar_resultados(
                partida_id, pontuacoes, set(apuracao.vencedores)
            )
            self.model.commit()

            jogadores = {
                jogador_id: {
                    "idJogador": jogador_id,
                    "nome": nomes[jogador_id],
                    "pontos": mao.categoria.forca,
                    "combinacao": mao.categoria.nome_exibicao,
                    "cartas": [carta.como_dict() for carta in mao.cartas],
                    "desempate": list(mao.desempate),
                }
                for jogador_id, mao in apuracao.maos.items()
            }
            return {
                "idPartida": partida_id,
                "status": "finalizada",
                "estrategia": APURACAO_POKER,
                "pontuacoes": [jogadores[jogador_id] for jogador_id in sorted(jogadores)],
                "vencedores": [jogadores[jogador_id] for jogador_id in apuracao.vencedores],
            }
        except PokerFacadeError:
            self.model.rollback()
            raise

    def revelar_proxima_etapa(self, partida_id, jogador_id):
        """US23 (flop) e US24 (turn): revela a próxima etapa (padrão State)."""
        self.model.connection.execute("BEGIN IMMEDIATE")
        try:
            partida = self.model.buscar_partida(partida_id)
            if partida is None:
                raise PokerFacadeError("Partida não encontrada.", 404)
            if not self.model.jogador_existe(jogador_id):
                raise PokerFacadeError("Jogador não encontrado.", 404)
            if partida["responsavel_id"] != jogador_id:
                raise PokerFacadeError(
                    "Somente o responsável pela partida (dealer) pode revelar as cartas da mesa.",
                    403,
                )
            if partida["status"] != "em_andamento":
                raise PokerFacadeError(
                    "Somente partidas em andamento podem revelar cartas da mesa.", 409
                )

            mesa = self._montar_mesa(partida)
            try:
                novas = mesa.avancar()
            except EtapaEncerradaError as erro:
                raise PokerFacadeError(erro.mensagem, 409) from erro

            primeira_posicao = len(mesa.cartas) - len(novas) + 1
            for posicao, carta in enumerate(novas, start=primeira_posicao):
                self.model.salvar_carta_mesa(
                    partida_id, carta.valor, carta.naipe, posicao
                )
            self.model.atualizar_etapa(partida_id, mesa.etapa.nome)
            self.model.commit()
            return {
                "idPartida": partida_id,
                "etapa": mesa.etapa.nome,
                "cartasReveladas": [carta.como_dict() for carta in novas],
                "cartasComunitarias": [carta.como_dict() for carta in mesa.cartas],
            }
        except PokerFacadeError:
            self.model.rollback()
            raise

    def consultar_mesa(self, partida_id):
        """US23 e US24: etapa atual e cartas comunitárias visíveis a todos."""
        partida = self.model.buscar_partida(partida_id)
        if partida is None:
            raise PokerFacadeError("Partida não encontrada.", 404)
        if partida["status"] == "aberta":
            raise PokerFacadeError(
                "A partida ainda não foi iniciada; as cartas não foram distribuídas.",
                409,
            )
        return {
            "idPartida": partida_id,
            "etapa": partida["etapa"],
            "cartasComunitarias": [
                {"valor": registro["valor"], "naipe": registro["naipe"]}
                for registro in self.model.listar_cartas_mesa(partida_id)
            ],
        }

    def _montar_mesa(self, partida):
        """Cria o contexto do State com a etapa gravada e o baralho restante."""
        partida_id = partida["id"]
        cartas_mesa = [
            Carta(registro["valor"], registro["naipe"])
            for registro in self.model.listar_cartas_mesa(partida_id)
        ]
        cartas_jogadores = [
            Carta(registro["valor"], registro["naipe"])
            for registro in self.model.listar_cartas_da_partida(partida_id)
        ]
        return MesaComunitaria(
            etapa=obter_etapa(partida["etapa"]),
            cartas_reveladas=cartas_mesa,
            baralho=baralho_restante(cartas_jogadores + cartas_mesa),
            embaralhar=self.embaralhar,
        )

    def consultar_cartas(self, partida_id, jogador_id):
        """US16: devolve somente as cartas privadas do próprio jogador."""
        partida = self.model.buscar_partida(partida_id)
        if partida is None:
            raise PokerFacadeError("Partida não encontrada.", 404)
        if not self.model.jogador_existe(jogador_id):
            raise PokerFacadeError("Jogador não encontrado.", 404)

        mao = MaoJogadorProxy(
            self.model, partida_id, dono_id=jogador_id, solicitante_id=jogador_id
        )
        try:
            cartas = mao.obter_cartas()
        except AcessoNegadoError as erro:
            raise PokerFacadeError(erro.mensagem, 403) from erro

        if partida["status"] == "aberta":
            raise PokerFacadeError(
                "A partida ainda não foi iniciada; as cartas não foram distribuídas.",
                409,
            )
        if not cartas:
            raise PokerFacadeError(
                "Não há cartas distribuídas para este jogador nesta rodada.", 409
            )

        return {
            "idPartida": partida_id,
            "idJogador": jogador_id,
            "rodada": RODADA_UNICA,
            "cartas": cartas,
        }


def obter_fachada_poker():
    """Reutiliza a Fachada durante a requisição atual."""
    if "poker_facade" not in g:
        g.poker_facade = PokerFacade()
    return g.poker_facade
