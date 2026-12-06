"""US23 e US24: testes unitários do padrão State, sem banco de dados."""
import pytest

from app.states.etapas_mao import (
    ETAPAS,
    EtapaEncerradaError,
    EtapaMao,
    Flop,
    MesaComunitaria,
    PreFlop,
    Turn,
    baralho_restante,
    obter_etapa,
)
from app.strategies.mao import Carta


def sem_embaralhar(baralho):
    """Mantém a ordem do baralho para o resultado ser previsível."""


def _mesa(etapa=None, cartas=(), baralho=None, embaralhar=sem_embaralhar):
    return MesaComunitaria(
        etapa=etapa or PreFlop(),
        cartas_reveladas=cartas,
        baralho=baralho if baralho is not None else baralho_restante([]),
        embaralhar=embaralhar,
    )


class TestObterEtapa:
    @pytest.mark.parametrize("nome, classe", [
        ("pre_flop", PreFlop), ("flop", Flop), ("turn", Turn),
    ])
    def test_cria_o_estado_pelo_nome_gravado(self, nome, classe):
        etapa = obter_etapa(nome)
        assert isinstance(etapa, classe)
        assert etapa.nome == nome

    @pytest.mark.parametrize("nome", ["river", "showdown", None])
    def test_nome_desconhecido_gera_erro(self, nome):
        with pytest.raises(ValueError):
            obter_etapa(nome)

    def test_etapas_na_ordem_da_mao(self):
        assert list(ETAPAS) == ["pre_flop", "flop", "turn"]

    def test_todas_as_etapas_implementam_a_interface(self):
        assert all(issubclass(classe, EtapaMao) for classe in ETAPAS.values())


class TestTransicoes:
    def test_cada_estado_decide_a_propria_transicao(self):
        assert isinstance(PreFlop().proxima_etapa(), Flop)
        assert isinstance(Flop().proxima_etapa(), Turn)

    def test_turn_nao_tem_proxima_etapa(self):
        with pytest.raises(EtapaEncerradaError):
            Turn().proxima_etapa()

    def test_us23_pre_flop_revela_o_flop_com_tres_cartas(self):
        mesa = _mesa()
        novas = mesa.avancar()
        assert isinstance(mesa.etapa, Flop)
        assert len(novas) == 3
        assert mesa.cartas == novas

    def test_us24_flop_revela_o_turn_com_uma_carta(self):
        mesa = _mesa()
        flop = mesa.avancar()
        novas = mesa.avancar()
        assert isinstance(mesa.etapa, Turn)
        assert len(novas) == 1
        assert mesa.cartas == flop + novas

    def test_no_turn_nao_avanca_e_mantem_a_mesa(self):
        mesa = _mesa()
        mesa.avancar()
        mesa.avancar()
        cartas_antes = list(mesa.cartas)

        with pytest.raises(EtapaEncerradaError) as erro:
            mesa.avancar()

        assert erro.value.mensagem == Turn.MENSAGEM
        assert isinstance(mesa.etapa, Turn)
        assert mesa.cartas == cartas_antes

    def test_continua_de_uma_etapa_gravada_com_as_cartas_ja_reveladas(self):
        flop = [Carta("2", "copas"), Carta("3", "copas"), Carta("4", "copas")]
        mesa = _mesa(etapa=Flop(), cartas=flop, baralho=baralho_restante(flop))

        novas = mesa.avancar()

        assert novas == [Carta("A", "espadas")]
        assert mesa.cartas == flop + novas


class TestMesaComunitaria:
    def test_retira_as_cartas_do_topo_do_baralho(self):
        mesa = _mesa()
        assert mesa.avancar() == [
            Carta("A", "espadas"), Carta("K", "espadas"), Carta("Q", "espadas"),
        ]
        assert mesa.avancar() == [Carta("J", "espadas")]

    def test_usa_a_funcao_de_embaralhar_injetada(self):
        chamadas = []

        def inverter(baralho):
            chamadas.append(len(baralho))
            baralho.reverse()

        mesa = _mesa(embaralhar=inverter)

        assert chamadas == [52]
        assert mesa.avancar() == [
            Carta("2", "copas"), Carta("3", "copas"), Carta("4", "copas"),
        ]

    def test_cartas_reveladas_sao_todas_diferentes(self):
        mesa = _mesa()
        mesa.avancar()
        mesa.avancar()
        assert len(set(mesa.cartas)) == 4

    def test_nao_aceita_mais_de_cinco_cartas_na_mesa(self):
        cartas = [Carta(valor, "copas") for valor in ("2", "3", "4", "5", "6")]
        mesa = _mesa(etapa=Flop(), cartas=cartas)
        with pytest.raises(ValueError):
            mesa.avancar()
        assert mesa.cartas == cartas
        assert isinstance(mesa.etapa, Flop)

    def test_baralho_insuficiente_gera_erro(self):
        mesa = _mesa(baralho=[Carta("2", "copas")])
        with pytest.raises(ValueError):
            mesa.avancar()
        assert isinstance(mesa.etapa, PreFlop)


class TestBaralhoRestante:
    def test_baralho_completo_tem_52_cartas_distintas(self):
        baralho = baralho_restante([])
        assert len(baralho) == 52
        assert len(set(baralho)) == 52

    def test_exclui_as_cartas_ja_usadas(self):
        usadas = [Carta("A", "copas"), Carta("K", "espadas")]
        baralho = baralho_restante(usadas)
        assert len(baralho) == 50
        assert not set(usadas) & set(baralho)
