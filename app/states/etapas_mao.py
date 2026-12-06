"""Etapas da mão e revelação das cartas comunitárias (padrão State).

Épico 6 — Controle das rodadas:

- US23: como sistema, gostaria de revelar as cartas do flop após o
  encerramento da primeira rodada de apostas, para permitir a continuação da mão.
- US24: como sistema, gostaria de revelar a carta do turn após a rodada
  correspondente de apostas, para continuar a partida.

Participantes do padrão:

- ``EtapaMao``: interface do estado. Diz o nome da etapa e como avançar.
- ``PreFlop``, ``Flop`` e ``Turn``: estados concretos. Cada um sabe qual é a
  etapa seguinte e quantas cartas são viradas ao entrar nela.
- ``MesaComunitaria``: contexto. Guarda a etapa atual, as cartas já reveladas
  e o baralho restante, e delega ``avancar()`` à etapa atual.

O river (US25) fica para outra história: basta criar a classe ``River`` e
fazer ``Turn.proxima_etapa()`` devolvê-la, sem mexer no contexto nem na Fachada.
"""
from abc import ABC, abstractmethod

from app.strategies.mao import NAIPES, VALORES_CARTAS, Carta


MAXIMO_CARTAS_COMUNITARIAS = 5


class EtapaEncerradaError(Exception):
    """Não há próxima etapa: nenhuma carta comunitária a revelar."""

    def __init__(self, mensagem):
        super().__init__(mensagem)
        self.mensagem = mensagem


class EtapaMao(ABC):
    """Estado da mão. Cada etapa conhece a próxima e o que revelar."""

    nome = None
    # Quantas cartas comunitárias são viradas quando a mão entra nesta etapa.
    cartas_reveladas_ao_entrar = 0

    def avancar(self, mesa):
        """Revela as cartas da próxima etapa e troca o estado da mesa."""
        proxima = self.proxima_etapa()
        mesa.revelar(proxima.cartas_reveladas_ao_entrar)
        mesa.etapa = proxima

    @abstractmethod
    def proxima_etapa(self):
        """Etapa que vem depois desta."""


class PreFlop(EtapaMao):
    """Só as cartas privadas foram distribuídas."""

    nome = "pre_flop"

    def proxima_etapa(self):
        return Flop()


class Flop(EtapaMao):
    """US23: três cartas comunitárias viradas."""

    nome = "flop"
    cartas_reveladas_ao_entrar = 3

    def proxima_etapa(self):
        return Turn()


class Turn(EtapaMao):
    """US24: quarta carta comunitária virada. Última etapa implementada."""

    nome = "turn"
    cartas_reveladas_ao_entrar = 1

    MENSAGEM = "O turn já foi revelado; não há mais cartas comunitárias a revelar."

    def proxima_etapa(self):
        raise EtapaEncerradaError(self.MENSAGEM)


ETAPAS = {etapa.nome: etapa for etapa in (PreFlop, Flop, Turn)}


def obter_etapa(nome):
    """Cria o estado a partir do nome gravado no banco."""
    try:
        return ETAPAS[nome]()
    except KeyError as erro:
        raise ValueError(f"Etapa desconhecida: {nome}.") from erro


def baralho_restante(cartas_usadas):
    """Cartas do baralho de 52 que ainda não estão na mão de ninguém nem na mesa."""
    usadas = {(carta.valor, carta.naipe) for carta in cartas_usadas}
    return [
        Carta(valor, naipe)
        for naipe in NAIPES
        for valor in VALORES_CARTAS
        if (valor, naipe) not in usadas
    ]


class MesaComunitaria:
    """Contexto do State: a mesa delega a revelação à etapa atual."""

    def __init__(self, etapa, cartas_reveladas, baralho, embaralhar):
        self.etapa = etapa
        self.cartas = list(cartas_reveladas)
        self._baralho = list(baralho)
        embaralhar(self._baralho)
        self.novas_cartas = []

    def avancar(self):
        """Passa para a próxima etapa e devolve as cartas viradas agora."""
        self.etapa.avancar(self)
        return list(self.novas_cartas)

    def revelar(self, quantidade):
        if len(self.cartas) + quantidade > MAXIMO_CARTAS_COMUNITARIAS:
            raise ValueError("A mesa não comporta mais de 5 cartas comunitárias.")
        if quantidade > len(self._baralho):
            raise ValueError("Não há cartas suficientes no baralho.")
        self.novas_cartas = [self._baralho.pop() for _ in range(quantidade)]
        self.cartas.extend(self.novas_cartas)
