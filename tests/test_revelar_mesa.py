"""US23 e US24: revelação do flop e do turn pela Fachada e pela API."""
import sqlite3

import pytest

from app.database import create_tables, get_db
from app.facades.poker_facade import PokerFacade, PokerFacadeError


def sem_embaralhar(baralho):
    """Mantém a ordem do baralho: as cartas saem de A de espadas para baixo."""


def _criar_mesa(app, quantidade_jogadores=2):
    """Cria jogadores e uma mesa aberta; o primeiro jogador é o responsável."""
    with app.app_context():
        db = get_db()
        jogadores = [
            db.execute(
                "INSERT INTO jogadores (nome, email, senha) VALUES (?, ?, ?)",
                (f"Jogador {indice}", f"mesa{indice}@poker.com", "hash")
            ).lastrowid
            for indice in range(quantidade_jogadores)
        ]
        partida_id = db.execute(
            "INSERT INTO partidas (nome) VALUES ('Mesa da US23')"
        ).lastrowid
        db.commit()

        fachada = PokerFacade(embaralhar=sem_embaralhar)
        for jogador_id in jogadores:
            fachada.entrar_partida(partida_id, jogador_id)
    return partida_id, jogadores


def _criar_partida_iniciada(app, quantidade_jogadores=2):
    """Jogador 0 recebe A♠ K♠ e jogador 1 recebe Q♠ J♠ (baralho sem embaralhar)."""
    partida_id, jogadores = _criar_mesa(app, quantidade_jogadores)
    with app.app_context():
        PokerFacade(embaralhar=sem_embaralhar).iniciar_partida(partida_id, jogadores[0])
    return partida_id, jogadores


def _revelar(app, partida_id, jogador_id):
    with app.app_context():
        return PokerFacade(embaralhar=sem_embaralhar).revelar_proxima_etapa(
            partida_id, jogador_id
        )


def _cartas_mesa_no_banco(app, partida_id):
    with app.app_context():
        return [
            (linha["valor"], linha["naipe"], linha["posicao"])
            for linha in get_db().execute(
                "SELECT valor, naipe, posicao FROM cartas_mesa "
                "WHERE partida_id = ? ORDER BY posicao",
                (partida_id,)
            )
        ]


def _etapa_no_banco(app, partida_id):
    with app.app_context():
        return get_db().execute(
            "SELECT etapa FROM partidas WHERE id = ?", (partida_id,)
        ).fetchone()["etapa"]


class TestFachadaRevelar:
    def test_partida_iniciada_comeca_no_pre_flop_sem_cartas_na_mesa(self, app):
        partida_id, _ = _criar_partida_iniciada(app)
        assert _etapa_no_banco(app, partida_id) == "pre_flop"
        assert _cartas_mesa_no_banco(app, partida_id) == []

    def test_embaralhamento_injetado_torna_a_distribuicao_previsivel(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        with app.app_context():
            cartas = [
                (linha["jogador_id"], linha["valor"], linha["naipe"])
                for linha in get_db().execute(
                    "SELECT jogador_id, valor, naipe FROM cartas "
                    "WHERE partida_id = ? ORDER BY jogador_id, posicao",
                    (partida_id,)
                )
            ]
        assert cartas == [
            (jogadores[0], "A", "espadas"), (jogadores[0], "K", "espadas"),
            (jogadores[1], "Q", "espadas"), (jogadores[1], "J", "espadas"),
        ]

    def test_us23_revela_o_flop_com_tres_cartas(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app)

        dados = _revelar(app, partida_id, jogadores[0])

        flop = [
            {"valor": "10", "naipe": "espadas"},
            {"valor": "9", "naipe": "espadas"},
            {"valor": "8", "naipe": "espadas"},
        ]
        assert dados == {
            "idPartida": partida_id,
            "etapa": "flop",
            "cartasReveladas": flop,
            "cartasComunitarias": flop,
        }
        assert _etapa_no_banco(app, partida_id) == "flop"
        assert _cartas_mesa_no_banco(app, partida_id) == [
            ("10", "espadas", 1), ("9", "espadas", 2), ("8", "espadas", 3),
        ]

    def test_us24_revela_o_turn_com_uma_carta(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        _revelar(app, partida_id, jogadores[0])

        dados = _revelar(app, partida_id, jogadores[0])

        assert dados["etapa"] == "turn"
        assert dados["cartasReveladas"] == [{"valor": "7", "naipe": "espadas"}]
        assert len(dados["cartasComunitarias"]) == 4
        assert _etapa_no_banco(app, partida_id) == "turn"
        assert _cartas_mesa_no_banco(app, partida_id)[-1] == ("7", "espadas", 4)

    def test_depois_do_turn_nao_revela_mais_cartas(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        _revelar(app, partida_id, jogadores[0])
        _revelar(app, partida_id, jogadores[0])

        with pytest.raises(PokerFacadeError) as erro:
            _revelar(app, partida_id, jogadores[0])

        assert erro.value.status_code == 409
        assert erro.value.mensagem == (
            "O turn já foi revelado; não há mais cartas comunitárias a revelar."
        )
        assert len(_cartas_mesa_no_banco(app, partida_id)) == 4
        assert _etapa_no_banco(app, partida_id) == "turn"

    def test_cartas_da_mesa_nunca_repetem_as_dos_jogadores(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app, quantidade_jogadores=6)
        with app.app_context():
            fachada = PokerFacade()  # embaralhamento aleatório real
            fachada.revelar_proxima_etapa(partida_id, jogadores[0])
            fachada.revelar_proxima_etapa(partida_id, jogadores[0])
            privadas = {
                (linha["valor"], linha["naipe"])
                for linha in get_db().execute(
                    "SELECT valor, naipe FROM cartas WHERE partida_id = ?", (partida_id,)
                )
            }
        mesa = {(valor, naipe) for valor, naipe, _ in _cartas_mesa_no_banco(app, partida_id)}
        assert len(privadas) == 12
        assert len(mesa) == 4
        assert not privadas & mesa

    def test_somente_o_responsavel_pode_revelar(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        with pytest.raises(PokerFacadeError) as erro:
            _revelar(app, partida_id, jogadores[1])
        assert erro.value.status_code == 403
        assert _etapa_no_banco(app, partida_id) == "pre_flop"
        assert _cartas_mesa_no_banco(app, partida_id) == []

    def test_partida_inexistente(self, app):
        _, jogadores = _criar_partida_iniciada(app)
        with pytest.raises(PokerFacadeError) as erro:
            _revelar(app, 9999, jogadores[0])
        assert erro.value.status_code == 404
        assert erro.value.mensagem == "Partida não encontrada."

    def test_jogador_inexistente(self, app):
        partida_id, _ = _criar_partida_iniciada(app)
        with pytest.raises(PokerFacadeError) as erro:
            _revelar(app, partida_id, 9999)
        assert erro.value.status_code == 404
        assert erro.value.mensagem == "Jogador não encontrado."

    def test_partida_ainda_aberta_nao_revela(self, app):
        partida_id, jogadores = _criar_mesa(app)
        with pytest.raises(PokerFacadeError) as erro:
            _revelar(app, partida_id, jogadores[0])
        assert erro.value.status_code == 409

    def test_partida_finalizada_nao_revela(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        with app.app_context():
            PokerFacade().finalizar_partida(partida_id)
        with pytest.raises(PokerFacadeError) as erro:
            _revelar(app, partida_id, jogadores[0])
        assert erro.value.status_code == 409


class TestFinalizarComCartasDaMesa:
    def test_vencedor_usa_o_flop_e_o_turn(self, app):
        # Mãos: A♠ K♠ e Q♠ J♠. Mesa: 10♠ 9♠ 8♠ 7♠.
        # Jogador 0 faz flush; jogador 1 faz straight flush de 8 a Q.
        partida_id, jogadores = _criar_partida_iniciada(app)
        _revelar(app, partida_id, jogadores[0])
        _revelar(app, partida_id, jogadores[0])

        with app.app_context():
            dados = PokerFacade().finalizar_partida(partida_id)

        maos = {item["idJogador"]: item for item in dados["pontuacoes"]}
        assert maos[jogadores[0]]["combinacao"] == "Flush"
        assert maos[jogadores[0]]["desempate"] == [14, 13, 10, 9, 8]
        assert maos[jogadores[1]]["combinacao"] == "Straight flush"
        assert maos[jogadores[1]]["desempate"] == [12]
        assert [item["idJogador"] for item in dados["vencedores"]] == [jogadores[1]]

    def test_so_com_o_flop_ja_saem_combinacoes_alem_de_par(self, app):
        # Flop 10♠ 9♠ 8♠: jogador 1 (Q♠ J♠) já tem straight flush.
        partida_id, jogadores = _criar_partida_iniciada(app)
        _revelar(app, partida_id, jogadores[0])

        with app.app_context():
            dados = PokerFacade().finalizar_partida(partida_id)

        maos = {item["idJogador"]: item["combinacao"] for item in dados["pontuacoes"]}
        assert maos == {jogadores[0]: "Flush", jogadores[1]: "Straight flush"}

    def test_sem_cartas_na_mesa_mantem_a_avaliacao_das_duas_cartas(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        with app.app_context():
            dados = PokerFacade().finalizar_partida(partida_id)
        assert all(len(item["cartas"]) == 2 for item in dados["pontuacoes"])
        assert [item["idJogador"] for item in dados["vencedores"]] == [jogadores[0]]


class TestFachadaConsultarMesa:
    def test_mostra_a_etapa_e_as_cartas_reveladas(self, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        _revelar(app, partida_id, jogadores[0])

        with app.app_context():
            dados = PokerFacade().consultar_mesa(partida_id)

        assert dados["etapa"] == "flop"
        assert [carta["valor"] for carta in dados["cartasComunitarias"]] == ["10", "9", "8"]

    def test_pre_flop_sem_cartas(self, app):
        partida_id, _ = _criar_partida_iniciada(app)
        with app.app_context():
            dados = PokerFacade().consultar_mesa(partida_id)
        assert dados == {"idPartida": partida_id, "etapa": "pre_flop", "cartasComunitarias": []}

    def test_partida_inexistente(self, app):
        with app.app_context(), pytest.raises(PokerFacadeError) as erro:
            PokerFacade().consultar_mesa(9999)
        assert erro.value.status_code == 404

    def test_partida_aberta(self, app):
        partida_id, _ = _criar_mesa(app)
        with app.app_context(), pytest.raises(PokerFacadeError) as erro:
            PokerFacade().consultar_mesa(partida_id)
        assert erro.value.status_code == 409


class TestRotas:
    def test_post_revelar_percorre_flop_e_turn(self, client, app):
        partida_id, jogadores = _criar_partida_iniciada(app)

        etapas = []
        for _ in range(2):
            resposta = client.post(f"/poker/{partida_id}/revelar?idJogador={jogadores[0]}")
            assert resposta.status_code == 200
            corpo = resposta.get_json()
            assert corpo["mensagem"] == "Cartas da mesa reveladas com sucesso."
            etapas.append(corpo["dados"]["etapa"])

        assert etapas == ["flop", "turn"]
        extra = client.post(f"/poker/{partida_id}/revelar?idJogador={jogadores[0]}")
        assert extra.status_code == 409
        assert extra.get_json()["sucesso"] is False

    @pytest.mark.parametrize("parametro", ["", "?idJogador=", "?idJogador=abc", "?idJogador=0"])
    def test_post_revelar_valida_id_jogador(self, client, app, parametro):
        partida_id, _ = _criar_partida_iniciada(app)
        resposta = client.post(f"/poker/{partida_id}/revelar{parametro}")
        assert resposta.status_code == 400

    def test_post_revelar_por_outro_jogador_retorna_403(self, client, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        resposta = client.post(f"/poker/{partida_id}/revelar?idJogador={jogadores[1]}")
        assert resposta.status_code == 403
        assert resposta.get_json()["sucesso"] is False

    def test_revelar_aceita_somente_post(self, client, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        resposta = client.get(f"/poker/{partida_id}/revelar?idJogador={jogadores[0]}")
        assert resposta.status_code == 405

    def test_get_mesa(self, client, app):
        partida_id, jogadores = _criar_partida_iniciada(app)
        client.post(f"/poker/{partida_id}/revelar?idJogador={jogadores[0]}")

        resposta = client.get(f"/poker/{partida_id}/mesa")

        assert resposta.status_code == 200
        dados = resposta.get_json()["dados"]
        assert dados["etapa"] == "flop"
        assert len(dados["cartasComunitarias"]) == 3

    def test_get_mesa_de_partida_inexistente(self, client):
        assert client.get("/poker/9999/mesa").status_code == 404


def test_migracao_adiciona_a_coluna_etapa_em_banco_antigo(tmp_path):
    conn = sqlite3.connect(tmp_path / "antigo.db")
    conn.execute(
        "CREATE TABLE partidas (id INTEGER PRIMARY KEY, nome TEXT NOT NULL, "
        "participantes INTEGER NOT NULL DEFAULT 0, capacidade INTEGER NOT NULL DEFAULT 6, "
        "status TEXT NOT NULL DEFAULT 'aberta')"
    )
    conn.execute("INSERT INTO partidas (nome) VALUES ('Antiga')")
    conn.commit()

    create_tables(conn)

    assert conn.execute("SELECT etapa FROM partidas").fetchone()[0] == "pre_flop"
    conn.close()
