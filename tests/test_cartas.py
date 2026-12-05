from unittest.mock import Mock

import pytest

from app.database import get_db
from app.facades.poker_facade import PokerFacade, PokerFacadeError
from app.models.poker_model import PokerModel
from app.proxies.mao_jogador import (
    AcessoNegadoError,
    MaoJogador,
    MaoJogadorProxy,
    MaoJogadorReal,
)


MAO_ANA = [("A", "espadas"), ("10", "copas")]
MAO_BIA = [("K", "ouros"), ("2", "paus")]
MAO_CAIO = [("7", "copas"), ("Q", "espadas")]


def _como_json(mao):
    return [{"valor": valor, "naipe": naipe} for valor, naipe in mao]


# ---------------------------------------------------------------------------
# Preparação do banco
# ---------------------------------------------------------------------------

def _criar_jogador(db, indice):
    return db.execute(
        "INSERT INTO jogadores (nome, email, senha) VALUES (?, ?, ?)",
        (f"Jogador {indice}", f"cartas{indice}@poker.com", "hash")
    ).lastrowid


def _criar_partida(app, maos, status="em_andamento", extras_fora=0):
    """Cria uma partida com um participante por mão e grava as cartas.

    ``maos`` vazias criam participantes sem cartas. ``extras_fora`` cria
    jogadores cadastrados que não participam da partida.
    """
    with app.app_context():
        db = get_db()
        participantes = [_criar_jogador(db, indice) for indice in range(len(maos))]
        de_fora = [
            _criar_jogador(db, len(maos) + indice) for indice in range(extras_fora)
        ]
        partida_id = db.execute(
            "INSERT INTO partidas (nome, participantes, status, responsavel_id) "
            "VALUES (?, ?, ?, ?)",
            ("Mesa das cartas", len(participantes), status,
             participantes[0] if participantes else None)
        ).lastrowid
        for jogador_id, mao in zip(participantes, maos):
            db.execute(
                "INSERT INTO participantes (partida_id, jogador_id) VALUES (?, ?)",
                (partida_id, jogador_id)
            )
            for posicao, (valor, naipe) in enumerate(mao, start=1):
                db.execute(
                    "INSERT INTO cartas (partida_id, jogador_id, valor, naipe, posicao) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (partida_id, jogador_id, valor, naipe, posicao)
                )
        db.commit()
    return partida_id, participantes, de_fora


# ---------------------------------------------------------------------------
# 1. Proxy de proteção
# ---------------------------------------------------------------------------

class ModeloFalso:
    """Modelo em memória que registra cada leitura de cartas."""

    def __init__(self, participantes, cartas):
        self.participantes = set(participantes)
        self.cartas = cartas
        self.leituras_de_cartas = []

    def jogador_participa(self, partida_id, jogador_id):
        return (partida_id, jogador_id) in self.participantes

    def listar_cartas_do_jogador(self, partida_id, jogador_id):
        self.leituras_de_cartas.append((partida_id, jogador_id))
        return [
            {"valor": valor, "naipe": naipe}
            for valor, naipe in self.cartas.get((partida_id, jogador_id), [])
        ]


@pytest.fixture
def modelo_falso():
    return ModeloFalso(
        participantes={(1, 7), (1, 8)},
        cartas={(1, 7): MAO_ANA, (1, 8): MAO_BIA},
    )


def test_proxy_e_objeto_real_implementam_a_mesma_interface(modelo_falso):
    assert isinstance(MaoJogadorProxy(modelo_falso, 1, 7, 7), MaoJogador)
    assert isinstance(MaoJogadorReal(modelo_falso, 1, 7), MaoJogador)


def test_proxy_libera_as_cartas_ao_dono(modelo_falso):
    mao = MaoJogadorProxy(modelo_falso, partida_id=1, dono_id=7, solicitante_id=7)

    assert mao.obter_cartas() == _como_json(MAO_ANA)
    assert modelo_falso.leituras_de_cartas == [(1, 7)]


def test_proxy_bloqueia_outro_jogador_da_mesma_partida(modelo_falso):
    mao = MaoJogadorProxy(modelo_falso, partida_id=1, dono_id=7, solicitante_id=8)

    with pytest.raises(AcessoNegadoError) as erro:
        mao.obter_cartas()

    assert erro.value.mensagem == MaoJogadorProxy.MENSAGEM_OUTRO_JOGADOR
    # O objeto real nem chegou a consultar as cartas.
    assert modelo_falso.leituras_de_cartas == []


def test_proxy_bloqueia_jogador_fora_da_partida(modelo_falso):
    mao = MaoJogadorProxy(modelo_falso, partida_id=1, dono_id=99, solicitante_id=99)

    with pytest.raises(AcessoNegadoError) as erro:
        mao.obter_cartas()

    assert erro.value.mensagem == MaoJogadorProxy.MENSAGEM_FORA_DA_PARTIDA
    assert modelo_falso.leituras_de_cartas == []


def test_proxy_bloqueia_participante_de_outra_partida(modelo_falso):
    mao = MaoJogadorProxy(modelo_falso, partida_id=2, dono_id=7, solicitante_id=7)

    with pytest.raises(AcessoNegadoError):
        mao.obter_cartas()

    assert modelo_falso.leituras_de_cartas == []


def test_objeto_real_devolve_somente_valor_e_naipe():
    modelo = Mock()
    modelo.listar_cartas_do_jogador.return_value = [
        {"valor": "A", "naipe": "espadas", "jogador_id": 7, "posicao": 1},
    ]

    cartas = MaoJogadorReal(modelo, 1, 7).obter_cartas()

    assert cartas == [{"valor": "A", "naipe": "espadas"}]
    modelo.listar_cartas_do_jogador.assert_called_once_with(1, 7)


# ---------------------------------------------------------------------------
# 2. Modelo
# ---------------------------------------------------------------------------

def test_modelo_lista_somente_as_cartas_do_jogador_pedido(app):
    partida_id, (ana, bia), _ = _criar_partida(app, [MAO_ANA, MAO_BIA])

    with app.app_context():
        modelo = PokerModel(get_db())
        cartas_ana = modelo.listar_cartas_do_jogador(partida_id, ana)
        cartas_bia = modelo.listar_cartas_do_jogador(partida_id, bia)

    assert [(c["valor"], c["naipe"]) for c in cartas_ana] == MAO_ANA
    assert [(c["valor"], c["naipe"]) for c in cartas_bia] == MAO_BIA


# ---------------------------------------------------------------------------
# 3. Fachada
# ---------------------------------------------------------------------------

def _consultar(app, partida_id, jogador_id):
    with app.app_context():
        return PokerFacade().consultar_cartas(partida_id, jogador_id)


def _erro_da_fachada(app, partida_id, jogador_id):
    with pytest.raises(PokerFacadeError) as erro:
        _consultar(app, partida_id, jogador_id)
    return erro.value


def test_fachada_retorna_as_cartas_do_jogador(app):
    partida_id, (ana, _bia), _ = _criar_partida(app, [MAO_ANA, MAO_BIA])

    assert _consultar(app, partida_id, ana) == {
        "idPartida": partida_id,
        "idJogador": ana,
        "rodada": 1,
        "cartas": _como_json(MAO_ANA),
    }


def test_fachada_permite_consultar_apos_a_finalizacao(app):
    partida_id, (ana, _bia), _ = _criar_partida(
        app, [MAO_ANA, MAO_BIA], status="finalizada"
    )

    assert _consultar(app, partida_id, ana)["cartas"] == _como_json(MAO_ANA)


def test_fachada_partida_inexistente_retorna_404(app):
    _partida_id, (ana, _bia), _ = _criar_partida(app, [MAO_ANA, MAO_BIA])

    erro = _erro_da_fachada(app, 999, ana)

    assert (erro.status_code, erro.mensagem) == (404, "Partida não encontrada.")


def test_fachada_jogador_inexistente_retorna_404(app):
    partida_id, _jogadores, _ = _criar_partida(app, [MAO_ANA, MAO_BIA])

    erro = _erro_da_fachada(app, partida_id, 999)

    assert (erro.status_code, erro.mensagem) == (404, "Jogador não encontrado.")


def test_fachada_jogador_fora_da_partida_retorna_403(app):
    partida_id, _jogadores, (de_fora,) = _criar_partida(
        app, [MAO_ANA, MAO_BIA], extras_fora=1
    )

    erro = _erro_da_fachada(app, partida_id, de_fora)

    assert erro.status_code == 403
    assert erro.mensagem == MaoJogadorProxy.MENSAGEM_FORA_DA_PARTIDA


def test_fachada_partida_nao_iniciada_retorna_409(app):
    partida_id, (ana, _bia), _ = _criar_partida(app, [[], []], status="aberta")

    erro = _erro_da_fachada(app, partida_id, ana)

    assert erro.status_code == 409
    assert erro.mensagem == (
        "A partida ainda não foi iniciada; as cartas não foram distribuídas."
    )


def test_fachada_rodada_sem_cartas_distribuidas_retorna_409(app):
    partida_id, (ana, _bia), _ = _criar_partida(app, [[], []])

    erro = _erro_da_fachada(app, partida_id, ana)

    assert erro.status_code == 409
    assert erro.mensagem == "Não há cartas distribuídas para este jogador nesta rodada."


def test_fachada_verifica_participacao_antes_do_estado_da_partida(app):
    partida_id, _jogadores, (de_fora,) = _criar_partida(
        app, [[], []], status="aberta", extras_fora=1
    )

    assert _erro_da_fachada(app, partida_id, de_fora).status_code == 403


# ---------------------------------------------------------------------------
# 4. Rota HTTP com a fachada mockada
# ---------------------------------------------------------------------------

@pytest.fixture
def fachada_mock(monkeypatch):
    fachada = Mock(spec=PokerFacade)
    monkeypatch.setattr("app.routes.poker.obter_fachada_poker", lambda: fachada)
    return fachada


def test_rota_retorna_200_com_as_cartas(client, fachada_mock):
    fachada_mock.consultar_cartas.return_value = {
        "idPartida": 1,
        "idJogador": 7,
        "rodada": 1,
        "cartas": _como_json(MAO_ANA),
    }

    response = client.get("/poker/1/cartas?idJogador=7")

    assert response.status_code == 200
    assert response.get_json() == {
        "sucesso": True,
        "mensagem": "Cartas do jogador recuperadas com sucesso.",
        "dados": {
            "idPartida": 1,
            "idJogador": 7,
            "rodada": 1,
            "cartas": [
                {"valor": "A", "naipe": "espadas"},
                {"valor": "10", "naipe": "copas"},
            ],
        },
    }
    fachada_mock.consultar_cartas.assert_called_once_with(1, 7)


@pytest.mark.parametrize(
    ("mensagem", "status_code"),
    [
        ("Partida não encontrada.", 404),
        ("Jogador não encontrado.", 404),
        (MaoJogadorProxy.MENSAGEM_FORA_DA_PARTIDA, 403),
        ("A partida ainda não foi iniciada; as cartas não foram distribuídas.", 409),
        ("Não há cartas distribuídas para este jogador nesta rodada.", 409),
    ],
)
def test_rota_converte_erros_da_fachada(client, fachada_mock, mensagem, status_code):
    fachada_mock.consultar_cartas.side_effect = PokerFacadeError(mensagem, status_code)

    response = client.get("/poker/1/cartas?idJogador=7")

    assert response.status_code == status_code
    assert response.get_json() == {
        "sucesso": False,
        "mensagem": mensagem,
        "erro": mensagem,
    }


@pytest.mark.parametrize("query", ["", "?idJogador=", "?idJogador=abc", "?idJogador=0"])
def test_rota_rejeita_id_jogador_invalido_sem_chamar_a_fachada(
    client, fachada_mock, query
):
    response = client.get(f"/poker/1/cartas{query}")

    assert response.status_code == 400
    assert response.get_json()["sucesso"] is False
    fachada_mock.consultar_cartas.assert_not_called()


def test_rota_aceita_somente_get(client, fachada_mock):
    response = client.post("/poker/1/cartas?idJogador=7")

    assert response.status_code == 405
    fachada_mock.consultar_cartas.assert_not_called()


# ---------------------------------------------------------------------------
# 5. Privacidade com vários jogadores (sem mocks)
# ---------------------------------------------------------------------------

def test_cada_jogador_recebe_somente_as_proprias_cartas(client, app):
    maos = [MAO_ANA, MAO_BIA, MAO_CAIO]
    partida_id, jogadores, _ = _criar_partida(app, maos)

    for jogador_id, mao in zip(jogadores, maos):
        response = client.get(f"/poker/{partida_id}/cartas?idJogador={jogador_id}")

        assert response.status_code == 200
        dados = response.get_json()["dados"]
        assert set(dados) == {"idPartida", "idJogador", "rodada", "cartas"}
        assert dados["cartas"] == _como_json(mao)

        cartas_alheias = [
            carta
            for outra_mao in maos
            if outra_mao is not mao
            for carta in _como_json(outra_mao)
        ]
        assert not any(carta in dados["cartas"] for carta in cartas_alheias)


def test_jogador_fora_da_partida_nao_ve_nenhuma_carta(client, app):
    partida_id, _jogadores, (de_fora,) = _criar_partida(
        app, [MAO_ANA, MAO_BIA], extras_fora=1
    )

    response = client.get(f"/poker/{partida_id}/cartas?idJogador={de_fora}")

    assert response.status_code == 403
    corpo = response.get_json()
    assert "dados" not in corpo
    assert corpo["mensagem"] == MaoJogadorProxy.MENSAGEM_FORA_DA_PARTIDA


def test_cartas_consultadas_apos_iniciar_conferem_com_a_distribuicao(client, app):
    """Integração com a US13: vale para qualquer resultado do embaralhamento."""
    partida_id, jogadores, _ = _criar_partida(app, [[], [], []], status="aberta")
    assert client.post(
        f"/poker/{partida_id}/iniciar?idJogador={jogadores[0]}"
    ).status_code == 200

    with app.app_context():
        registros = get_db().execute(
            "SELECT jogador_id, valor, naipe FROM cartas "
            "WHERE partida_id = ? ORDER BY jogador_id, posicao",
            (partida_id,)
        ).fetchall()
    gravadas = {}
    for registro in registros:
        gravadas.setdefault(registro["jogador_id"], []).append(
            {"valor": registro["valor"], "naipe": registro["naipe"]}
        )

    vistas = {}
    for jogador_id in jogadores:
        response = client.get(f"/poker/{partida_id}/cartas?idJogador={jogador_id}")
        assert response.status_code == 200
        vistas[jogador_id] = response.get_json()["dados"]["cartas"]

    assert vistas == gravadas
    todas = [(c["valor"], c["naipe"]) for cartas in vistas.values() for c in cartas]
    assert len(todas) == len(set(todas)) == 2 * len(jogadores)
