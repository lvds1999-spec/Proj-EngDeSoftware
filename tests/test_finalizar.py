from unittest.mock import Mock

import pytest

from app.database import get_db
from app.facades.poker_facade import PokerFacade
from app.strategies.apuracao import ResultadoApuracao
from app.strategies.mao import Carta, Categoria, ResultadoMao


def _criar_rodada(app, maos):
    with app.app_context():
        db = get_db()
        jogador_ids = []
        for indice in range(len(maos)):
            cursor = db.execute(
                "INSERT INTO jogadores (nome, email, senha) VALUES (?, ?, ?)",
                (f"Jogador {indice}", f"resultado{indice}@poker.com", "hash")
            )
            jogador_ids.append(cursor.lastrowid)

        partida_id = db.execute(
            "INSERT INTO partidas (nome, participantes, status) "
            "VALUES (?, ?, 'em_andamento')",
            ("Mesa para resultado", len(jogador_ids))
        ).lastrowid

        for jogador_id, cartas in zip(jogador_ids, maos):
            db.execute(
                "INSERT INTO participantes (partida_id, jogador_id) VALUES (?, ?)",
                (partida_id, jogador_id)
            )
            for posicao, (valor, naipe) in enumerate(cartas, start=1):
                db.execute(
                    """
                    INSERT INTO cartas (partida_id, jogador_id, valor, naipe, posicao)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (partida_id, jogador_id, valor, naipe, posicao)
                )
        db.commit()
        return partida_id, jogador_ids


def _status_da_partida(app, partida_id):
    with app.app_context():
        return get_db().execute(
            "SELECT status FROM partidas WHERE id = ?", (partida_id,)
        ).fetchone()["status"]


def test_finalizar_avalia_as_combinacoes_e_persiste_resultado(client, app):
    # Regressão: pela soma antiga, K+Q (25) venceria A+2 (16).
    partida_id, jogador_ids = _criar_rodada(app, [
        [("A", "copas"), ("2", "ouros")],
        [("K", "paus"), ("Q", "espadas")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar")

    assert response.status_code == 200
    dados = response.get_json()["dados"]
    assert dados["status"] == "finalizada"
    assert dados["estrategia"] == "poker"
    assert dados["pontuacoes"] == [
        {
            "idJogador": jogador_ids[0],
            "nome": "Jogador 0",
            "pontos": 1,
            "combinacao": "Carta alta",
            "cartas": [
                {"valor": "A", "naipe": "copas"},
                {"valor": "2", "naipe": "ouros"},
            ],
            "desempate": [14, 2],
        },
        {
            "idJogador": jogador_ids[1],
            "nome": "Jogador 1",
            "pontos": 1,
            "combinacao": "Carta alta",
            "cartas": [
                {"valor": "K", "naipe": "paus"},
                {"valor": "Q", "naipe": "espadas"},
            ],
            "desempate": [13, 12],
        },
    ]
    assert dados["vencedores"] == [dados["pontuacoes"][0]]

    with app.app_context():
        resultados = get_db().execute(
            "SELECT jogador_id, pontos, vencedor FROM resultados "
            "WHERE partida_id = ? ORDER BY jogador_id",
            (partida_id,)
        ).fetchall()

    assert _status_da_partida(app, partida_id) == "finalizada"
    assert [(linha["pontos"], linha["vencedor"]) for linha in resultados] == [
        (1, 1),
        (1, 0),
    ]


def test_finalizar_com_tres_jogadores_retorna_vencedor_e_combinacao_de_cada_um(
    client, app
):
    partida_id, jogador_ids = _criar_rodada(app, [
        [("K", "copas"), ("Q", "ouros")],
        [("5", "paus"), ("5", "espadas")],
        [("9", "copas"), ("9", "ouros")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar")

    assert response.status_code == 200
    dados = response.get_json()["dados"]
    assert [item["combinacao"] for item in dados["pontuacoes"]] == [
        "Carta alta", "Par", "Par"
    ]
    assert [item["pontos"] for item in dados["pontuacoes"]] == [1, 2, 2]
    assert [item["idJogador"] for item in dados["vencedores"]] == [jogador_ids[2]]
    assert dados["vencedores"][0]["desempate"] == [9]


def test_finalizar_regressao_par_de_2_vence_cartas_altas(client, app):
    # Pela soma antiga, K+Q (25) venceria o par de 2 (4).
    partida_id, jogador_ids = _criar_rodada(app, [
        [("K", "copas"), ("Q", "ouros")],
        [("2", "paus"), ("2", "espadas")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar")

    assert response.status_code == 200
    vencedores = response.get_json()["dados"]["vencedores"]
    assert [item["idJogador"] for item in vencedores] == [jogador_ids[1]]
    assert vencedores[0]["combinacao"] == "Par"


def test_finalizar_reconhece_empate_e_retorna_todos_os_vencedores(client, app):
    partida_id, jogador_ids = _criar_rodada(app, [
        [("A", "copas"), ("K", "ouros")],
        [("A", "espadas"), ("K", "paus")],
        [("A", "ouros"), ("Q", "copas")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar")

    assert response.status_code == 200
    vencedores = response.get_json()["dados"]["vencedores"]
    assert [item["idJogador"] for item in vencedores] == jogador_ids[:2]
    assert all(item["desempate"] == [14, 13] for item in vencedores)


def test_finalizar_aceita_a_estrategia_poker_explicita(client, app):
    partida_id, _ = _criar_rodada(app, [
        [("A", "copas"), ("2", "ouros")],
        [("K", "paus"), ("Q", "espadas")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar?estrategia=poker")

    assert response.status_code == 200
    assert response.get_json()["dados"]["estrategia"] == "poker"


@pytest.mark.parametrize("estrategia", ["aleatoria", "maior_soma", "menor_soma"])
def test_finalizar_rejeita_estrategia_desconhecida(client, app, estrategia):
    partida_id, _ = _criar_rodada(app, [
        [("A", "copas"), ("2", "ouros")],
        [("K", "paus"), ("Q", "espadas")],
    ])

    response = client.post(
        f"/poker/{partida_id}/finalizar?estrategia={estrategia}"
    )

    assert response.status_code == 400
    assert response.get_json()["mensagem"] == "Estratégia de pontuação inválida."
    assert _status_da_partida(app, partida_id) == "em_andamento"


def test_finalizar_rejeita_rodada_sem_duas_cartas_por_jogador(client, app):
    partida_id, _ = _criar_rodada(app, [
        [("A", "copas")],
        [("K", "paus"), ("Q", "espadas")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar")

    assert response.status_code == 409
    assert _status_da_partida(app, partida_id) == "em_andamento"


def test_finalizar_rejeita_carta_invalida_gravada_no_banco(client, app):
    partida_id, _ = _criar_rodada(app, [
        [("Z", "copas"), ("2", "ouros")],
        [("K", "paus"), ("Q", "espadas")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar")

    assert response.status_code == 409
    assert response.get_json()["mensagem"] == "A rodada contém uma carta inválida."
    assert _status_da_partida(app, partida_id) == "em_andamento"


def test_fachada_delega_a_apuracao_injetada(app):
    partida_id, jogador_ids = _criar_rodada(app, [
        [("A", "copas"), ("2", "ouros")],
        [("K", "paus"), ("Q", "espadas")],
    ])
    mao = ResultadoMao(Categoria.PAR, (Carta("K", "paus"),), (13,))
    apuracao = Mock()
    apuracao.apurar.return_value = ResultadoApuracao(
        maos={jogador_ids[0]: mao, jogador_ids[1]: mao},
        vencedores=(jogador_ids[1],),
    )

    with app.app_context():
        dados = PokerFacade(apuracao=apuracao).finalizar_partida(partida_id)

    apuracao.apurar.assert_called_once_with({
        jogador_ids[0]: [Carta("A", "copas"), Carta("2", "ouros")],
        jogador_ids[1]: [Carta("K", "paus"), Carta("Q", "espadas")],
    })
    assert [item["idJogador"] for item in dados["vencedores"]] == [jogador_ids[1]]
