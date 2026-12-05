"""US27 - Contexto do padrão Strategy: encontra a melhor mão de um jogador."""
from itertools import combinations

from app.strategies.comparador import ComparadorDeMaos
from app.strategies.mao import TAMANHO_MAO


class AvaliadorDeMao:
    """Avalia as cartas de um jogador com as estratégias recebidas.

    As estratégias são injetadas e testadas da mais forte para a mais fraca;
    vale a primeira que reconhecer a mão. Com mais de 5 cartas, avalia cada
    combinação de 5 e devolve a mais forte segundo o comparador.
    """

    def __init__(self, estrategias, comparador=None):
        if not estrategias:
            raise ValueError("O avaliador precisa de pelo menos uma estratégia.")
        self._estrategias = tuple(
            sorted(estrategias, key=lambda estrategia: estrategia.categoria, reverse=True)
        )
        self._comparador = comparador or ComparadorDeMaos()

    @property
    def estrategias(self):
        return self._estrategias

    def avaliar(self, cartas):
        cartas = list(cartas)
        if not cartas:
            raise ValueError("Não há cartas para avaliar.")
        maos_candidatas = (
            combinations(cartas, TAMANHO_MAO) if len(cartas) > TAMANHO_MAO else [cartas]
        )
        return max(
            (self._melhor_combinacao(list(mao)) for mao in maos_candidatas),
            key=self._comparador.chave,
        )

    def _melhor_combinacao(self, cartas):
        resultados = (estrategia.avaliar(cartas) for estrategia in self._estrategias)
        resultado = next((item for item in resultados if item is not None), None)
        if resultado is None:
            raise ValueError("Nenhuma estratégia reconheceu a mão.")
        return resultado
