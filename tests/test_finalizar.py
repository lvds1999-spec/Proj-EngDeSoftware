import pytest

from app.database import get_db
from app.strategies.scoring import MaiorSomaStrategy, MenorSomaStrategy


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


@pytest.mark.parametrize(
    ("strategy", "expected_winner_index"),
    [("maior_soma", 1), ("menor_soma", 0)],
)
def test_finalizar_usa_a_estrategia_escolhida_e_persiste_resultado(
    client, app, strategy, expected_winner_index
):
    partida_id, jogador_ids = _criar_rodada(app, [
        [("A", "copas"), ("2", "ouros")],
        [("K", "paus"), ("Q", "espadas")],
    ])

    response = client.post(
        f"/poker/{partida_id}/finalizar?estrategia={strategy}"
    )

    assert response.status_code == 200
    dados = response.get_json()["dados"]
    assert dados["estrategia"] == strategy
    assert [item["pontos"] for item in dados["pontuacoes"]] == [16, 25]
    assert [item["idJogador"] for item in dados["vencedores"]] == [
        jogador_ids[expected_winner_index]
    ]

    with app.app_context():
        db = get_db()
        estado = db.execute(
            "SELECT status FROM partidas WHERE id = ?", (partida_id,)
        ).fetchone()
        resultados = db.execute(
            "SELECT jogador_id, pontos, vencedor FROM resultados "
            "WHERE partida_id = ? ORDER BY jogador_id",
            (partida_id,)
        ).fetchall()

    assert estado["status"] == "finalizada"
    assert [(linha["pontos"], linha["vencedor"]) for linha in resultados] == [
        (16, int(expected_winner_index == 0)),
        (25, int(expected_winner_index == 1)),
    ]


def test_finalizar_reconhece_empate_e_retorna_todos_os_vencedores(client, app):
    partida_id, jogador_ids = _criar_rodada(app, [
        [("K", "copas"), ("2", "ouros")],
        [("Q", "paus"), ("3", "espadas")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar")

    assert response.status_code == 200
    dados = response.get_json()["dados"]
    assert [item["idJogador"] for item in dados["vencedores"]] == jogador_ids
    assert [item["pontos"] for item in dados["vencedores"]] == [15, 15]
    assert dados["estrategia"] == "maior_soma"


def test_finalizar_rejeita_estrategia_desconhecida(client, app):
    partida_id, _ = _criar_rodada(app, [
        [("A", "copas"), ("2", "ouros")],
        [("K", "paus"), ("Q", "espadas")],
    ])

    response = client.post(
        f"/poker/{partida_id}/finalizar?estrategia=aleatoria"
    )

    assert response.status_code == 400
    with app.app_context():
        estado = get_db().execute(
            "SELECT status FROM partidas WHERE id = ?", (partida_id,)
        ).fetchone()
    assert estado["status"] == "em_andamento"


def test_finalizar_rejeita_rodada_sem_duas_cartas_por_jogador(client, app):
    partida_id, _ = _criar_rodada(app, [
        [("A", "copas")],
        [("K", "paus"), ("Q", "espadas")],
    ])

    response = client.post(f"/poker/{partida_id}/finalizar")

    assert response.status_code == 409
    with app.app_context():
        estado = get_db().execute(
            "SELECT status FROM partidas WHERE id = ?", (partida_id,)
        ).fetchone()
    assert estado["status"] == "em_andamento"


@pytest.mark.parametrize(
    ("strategy", "expected"),
    [
        (MaiorSomaStrategy(), {3}),
        (MenorSomaStrategy(), {1, 2}),
    ],
)
def test_estrategias_calculam_as_somas_e_resolvem_empates(strategy, expected):
    cartas = {1: ["K", "2"], 2: ["Q", "3"], 3: ["A", "2"]}
    pontuacoes = strategy.calcular_pontuacoes(cartas)

    assert pontuacoes == {1: 15, 2: 15, 3: 16}
    assert strategy.selecionar_vencedores(pontuacoes) == expected
