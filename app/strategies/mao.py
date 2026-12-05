"""Carta, categorias de combinação e resultado da avaliação de uma mão."""
from dataclasses import dataclass
from enum import IntEnum


PESOS_VALORES = {
    **{str(valor): valor for valor in range(2, 11)},
    "J": 11,
    "Q": 12,
    "K": 13,
    "A": 14,
}
VALORES_CARTAS = tuple(PESOS_VALORES)
NAIPES = ("copas", "ouros", "paus", "espadas")
TAMANHO_MAO = 5
AS_BAIXO = 1


@dataclass(frozen=True)
class Carta:
    """Carta do baralho. O ``peso`` é usado nas comparações (2 a 14; Ás = 14)."""

    valor: str
    naipe: str

    def __post_init__(self):
        if self.valor not in PESOS_VALORES or self.naipe not in NAIPES:
            raise ValueError(f"Carta inválida: {self.valor} de {self.naipe}.")

    @property
    def peso(self):
        return PESOS_VALORES[self.valor]

    def como_dict(self):
        return {"valor": self.valor, "naipe": self.naipe}


class Categoria(IntEnum):
    """Combinações do pôquer; o valor inteiro é a força da combinação."""

    CARTA_ALTA = 1
    PAR = 2
    DOIS_PARES = 3
    TRINCA = 4
    SEQUENCIA = 5
    FLUSH = 6
    FULL_HOUSE = 7
    QUADRA = 8
    STRAIGHT_FLUSH = 9
    ROYAL_FLUSH = 10

    @property
    def forca(self):
        return int(self)

    @property
    def nome_exibicao(self):
        return NOMES_CATEGORIAS[self]


NOMES_CATEGORIAS = {
    Categoria.CARTA_ALTA: "Carta alta",
    Categoria.PAR: "Par",
    Categoria.DOIS_PARES: "Dois pares",
    Categoria.TRINCA: "Trinca",
    Categoria.SEQUENCIA: "Sequência",
    Categoria.FLUSH: "Flush",
    Categoria.FULL_HOUSE: "Full house",
    Categoria.QUADRA: "Quadra",
    Categoria.STRAIGHT_FLUSH: "Straight flush",
    Categoria.ROYAL_FLUSH: "Royal flush",
}


@dataclass(frozen=True)
class ResultadoMao:
    """Combinação reconhecida em uma mão.

    ``cartas``: as cartas que formam a mão (até 5), na ordem de importância.
    ``desempate``: pesos comparados em ordem quando duas mãos têm a mesma
    categoria (ex.: par de A com kickers K, 9, 4 -> (14, 13, 9, 4)).
    """

    categoria: Categoria
    cartas: tuple
    desempate: tuple
