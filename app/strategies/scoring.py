from abc import ABC, abstractmethod


VALORES_CARTAS = {
    **{str(valor): valor for valor in range(2, 11)},
    "J": 11,
    "Q": 12,
    "K": 13,
    "A": 14,
}


class ScoringStrategy(ABC):
    """Define como comparar as pontuações de uma rodada."""

    nome = ""

    @abstractmethod
    def selecionar_vencedores(self, pontuacoes):
        raise NotImplementedError

    def calcular_pontuacoes(self, cartas_por_jogador):
        return {
            jogador_id: sum(VALORES_CARTAS[carta] for carta in cartas)
            for jogador_id, cartas in cartas_por_jogador.items()
        }


class MaiorSomaStrategy(ScoringStrategy):
    nome = "maior_soma"

    def selecionar_vencedores(self, pontuacoes):
        maior_pontuacao = max(pontuacoes.values())
        return {
            jogador_id
            for jogador_id, pontos in pontuacoes.items()
            if pontos == maior_pontuacao
        }


class MenorSomaStrategy(ScoringStrategy):
    nome = "menor_soma"

    def selecionar_vencedores(self, pontuacoes):
        menor_pontuacao = min(pontuacoes.values())
        return {
            jogador_id
            for jogador_id, pontos in pontuacoes.items()
            if pontos == menor_pontuacao
        }


ESTRATEGIAS_PONTUACAO = {
    MaiorSomaStrategy.nome: MaiorSomaStrategy,
    MenorSomaStrategy.nome: MenorSomaStrategy,
}
