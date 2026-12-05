"""US28 - Apuração da rodada: avalia a mão de cada jogador e define os vencedores."""
from dataclasses import dataclass

from app.strategies.avaliador import AvaliadorDeMao
from app.strategies.combinacoes import (
    CartaAlta,
    DoisPares,
    Flush,
    FullHouse,
    Par,
    Quadra,
    RoyalFlush,
    Sequencia,
    StraightFlush,
    Trinca,
)
from app.strategies.comparador import ComparadorDeMaos


@dataclass(frozen=True)
class ResultadoApuracao:
    """``maos``: jogador -> ``ResultadoMao``; ``vencedores``: ids empatados no topo."""

    maos: dict
    vencedores: tuple


class ApuracaoRodada:
    def __init__(self, avaliador, comparador):
        self._avaliador = avaliador
        self._comparador = comparador

    def apurar(self, cartas_por_jogador):
        if not cartas_por_jogador:
            raise ValueError("Não há jogadores para apurar.")
        maos = {
            jogador_id: self._avaliador.avaliar(cartas)
            for jogador_id, cartas in cartas_por_jogador.items()
        }
        melhor = max(maos.values(), key=self._comparador.chave)
        vencedores = tuple(sorted(
            jogador_id
            for jogador_id, mao in maos.items()
            if self._comparador.comparar(mao, melhor) == 0
        ))
        return ResultadoApuracao(maos=maos, vencedores=vencedores)


def criar_estrategias_padrao():
    """Único lugar que instancia as 10 estratégias de combinação."""
    return [
        RoyalFlush(),
        StraightFlush(),
        Quadra(),
        FullHouse(),
        Flush(),
        Sequencia(),
        Trinca(),
        DoisPares(),
        Par(),
        CartaAlta(),
    ]


def criar_apuracao_padrao():
    comparador = ComparadorDeMaos()
    avaliador = AvaliadorDeMao(criar_estrategias_padrao(), comparador)
    return ApuracaoRodada(avaliador, comparador)
