class PokerModel:
    """Encapsula as consultas e gravações do domínio do pôquer."""

    def __init__(self, connection):
        self.connection = connection

    def buscar_jogador_por_email(self, email):
        return self.connection.execute(
            "SELECT id FROM jogadores WHERE LOWER(email) = LOWER(?)",
            (email,)
        ).fetchone()

    def criar_jogador(self, nome, email, senha_hash):
        cursor = self.connection.execute(
            "INSERT INTO jogadores (nome, email, senha) VALUES (?, ?, ?)",
            (nome, email, senha_hash)
        )
        self.connection.commit()
        return cursor.lastrowid

    def listar_partidas_abertas(self):
        return self.connection.execute("""
            SELECT id, nome, participantes, capacidade
            FROM partidas
            WHERE status = 'aberta' AND participantes < capacidade
            ORDER BY id ASC
        """).fetchall()

    def buscar_partida(self, partida_id):
        return self.connection.execute(
            "SELECT id, participantes, capacidade, status, responsavel_id, etapa "
            "FROM partidas WHERE id = ?",
            (partida_id,)
        ).fetchone()

    def jogador_existe(self, jogador_id):
        return self.connection.execute(
            "SELECT 1 FROM jogadores WHERE id = ?",
            (jogador_id,)
        ).fetchone() is not None

    def jogador_participa(self, partida_id, jogador_id):
        return self.connection.execute(
            "SELECT 1 FROM participantes WHERE partida_id = ? AND jogador_id = ?",
            (partida_id, jogador_id)
        ).fetchone() is not None

    def adicionar_participante(self, partida_id, jogador_id):
        self.connection.execute(
            "INSERT INTO participantes (partida_id, jogador_id) VALUES (?, ?)",
            (partida_id, jogador_id)
        )
        self.connection.execute(
            "UPDATE partidas SET responsavel_id = COALESCE(responsavel_id, ?) "
            "WHERE id = ?",
            (jogador_id, partida_id)
        )
        self.connection.execute(
            "UPDATE partidas SET participantes = participantes + 1 "
            "WHERE id = ? AND status = 'aberta' AND participantes < capacidade",
            (partida_id,)
        )

    def listar_participantes(self, partida_id):
        return self.connection.execute(
            "SELECT jogador_id FROM participantes "
            "WHERE partida_id = ? ORDER BY jogador_id",
            (partida_id,)
        ).fetchall()

    def salvar_carta(self, partida_id, jogador_id, valor, naipe, posicao):
        self.connection.execute(
            """
            INSERT INTO cartas (partida_id, jogador_id, valor, naipe, posicao)
            VALUES (?, ?, ?, ?, ?)
            """,
            (partida_id, jogador_id, valor, naipe, posicao)
        )

    def iniciar_partida(self, partida_id, quantidade_participantes):
        self.connection.execute(
            """
            UPDATE partidas
            SET status = 'em_andamento', participantes = ?
            WHERE id = ? AND status = 'aberta'
            """,
            (quantidade_participantes, partida_id)
        )

    def listar_cartas_da_partida(self, partida_id):
        return self.connection.execute(
            """
            SELECT cartas.jogador_id, cartas.valor, cartas.naipe, jogadores.nome
            FROM cartas
            JOIN jogadores ON jogadores.id = cartas.jogador_id
            WHERE cartas.partida_id = ?
            ORDER BY cartas.jogador_id, cartas.posicao
            """,
            (partida_id,)
        ).fetchall()

    def listar_cartas_do_jogador(self, partida_id, jogador_id):
        """Cartas privadas de um único jogador; nunca as de outro."""
        return self.connection.execute(
            """
            SELECT valor, naipe
            FROM cartas
            WHERE partida_id = ? AND jogador_id = ?
            ORDER BY posicao
            """,
            (partida_id, jogador_id)
        ).fetchall()

    def listar_cartas_mesa(self, partida_id):
        """Cartas comunitárias já reveladas, na ordem em que foram viradas."""
        return self.connection.execute(
            "SELECT valor, naipe FROM cartas_mesa WHERE partida_id = ? ORDER BY posicao",
            (partida_id,)
        ).fetchall()

    def salvar_carta_mesa(self, partida_id, valor, naipe, posicao):
        self.connection.execute(
            "INSERT INTO cartas_mesa (partida_id, valor, naipe, posicao) "
            "VALUES (?, ?, ?, ?)",
            (partida_id, valor, naipe, posicao)
        )

    def atualizar_etapa(self, partida_id, etapa):
        self.connection.execute(
            "UPDATE partidas SET etapa = ? WHERE id = ?",
            (etapa, partida_id)
        )

    def salvar_resultados(self, partida_id, pontuacoes, vencedores):
        for jogador_id, pontos in pontuacoes.items():
            self.connection.execute(
                """
                INSERT INTO resultados (partida_id, jogador_id, pontos, vencedor)
                VALUES (?, ?, ?, ?)
                """,
                (partida_id, jogador_id, pontos, int(jogador_id in vencedores))
            )
        self.connection.execute(
            "UPDATE partidas SET status = 'finalizada' "
            "WHERE id = ? AND status = 'em_andamento'",
            (partida_id,)
        )

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()
