"""US27 - Estratégias de reconhecimento das combinações do pôquer (padrão Strategy).

Cada estratégia reconhece uma única combinação numa mão de até 5 cartas e
devolve um ``ResultadoMao`` ou ``None``. As estratégias não são exclusivas
(um full house também contém uma trinca): quem decide qual vale é o
``AvaliadorDeMao``, que as testa da mais forte para a mais fraca.
"""
from abc import ABC, abstractmethod

from app.strategies.mao import AS_BAIXO, TAMANHO_MAO, Categoria, ResultadoMao


def _ordenar(cartas):
    """Da carta mais alta para a mais baixa (naipe só para manter a ordem estável)."""
    return sorted(cartas, key=lambda carta: (carta.peso, carta.naipe), reverse=True)


def _separar_grupos(cartas, tamanhos):
    """Separa grupos de mesmo valor e completa a mão com os kickers.

    ``tamanhos`` indica os grupos pedidos, do mais importante para o menos
    importante: ``[4]`` quadra, ``[3, 2]`` full house, ``[3]`` trinca,
    ``[2, 2]`` dois pares e ``[2]`` par. Cada grupo usa o maior valor ainda
    disponível. Retorna ``(cartas_usadas, desempate)`` ou ``None``.
    """
    restantes = _ordenar(cartas)
    usadas, desempate = [], []
    for tamanho in tamanhos:
        por_valor = {}
        for carta in restantes:
            por_valor.setdefault(carta.peso, []).append(carta)
        candidatos = [grupo for grupo in por_valor.values() if len(grupo) >= tamanho]
        if not candidatos:
            return None
        grupo = max(candidatos, key=lambda cartas_do_valor: cartas_do_valor[0].peso)
        grupo = grupo[:tamanho]
        usadas.extend(grupo)
        desempate.append(grupo[0].peso)
        restantes = [carta for carta in restantes if carta not in grupo]

    kickers = restantes[:TAMANHO_MAO - len(usadas)]
    return usadas + kickers, desempate + [carta.peso for carta in kickers]


def _sequencia(cartas):
    """Retorna ``(cartas_da_maior_para_menor, carta_mais_alta)`` ou ``None``.

    O Ás vale alto (10-J-Q-K-A) ou baixo (A-2-3-4-5, cuja carta mais alta é
    o 5). Não há sequência dando a volta (Q-K-A-2-3).
    """
    if len(cartas) != TAMANHO_MAO:
        return None
    pesos = sorted({carta.peso for carta in cartas}, reverse=True)
    if len(pesos) != TAMANHO_MAO:
        return None

    pesos_as_baixo = sorted(
        (AS_BAIXO if peso == 14 else peso for peso in pesos), reverse=True
    )
    for ordem in (pesos, pesos_as_baixo):
        if ordem[0] - ordem[-1] == TAMANHO_MAO - 1:
            alta = ordem[0]
            as_baixo = alta < 14
            ordenadas = sorted(
                cartas,
                key=lambda carta: AS_BAIXO if as_baixo and carta.peso == 14 else carta.peso,
                reverse=True,
            )
            return ordenadas, alta
    return None


def _flush(cartas):
    return len(cartas) == TAMANHO_MAO and len({carta.naipe for carta in cartas}) == 1


class EstrategiaCombinacao(ABC):
    """Interface de estratégia: reconhece uma combinação do pôquer."""

    categoria = None

    @abstractmethod
    def avaliar(self, cartas):
        """Retorna ``ResultadoMao`` se a combinação existir nas cartas, senão ``None``."""

    def _resultado(self, cartas, desempate):
        return ResultadoMao(self.categoria, tuple(cartas), tuple(desempate))


class _EstrategiaDeGrupos(EstrategiaCombinacao):
    """Base das combinações formadas por cartas de mesmo valor."""

    tamanhos_grupos = ()

    def avaliar(self, cartas):
        separacao = _separar_grupos(cartas, self.tamanhos_grupos)
        return None if separacao is None else self._resultado(*separacao)


class RoyalFlush(EstrategiaCombinacao):
    categoria = Categoria.ROYAL_FLUSH

    def avaliar(self, cartas):
        sequencia = _sequencia(cartas)
        if not _flush(cartas) or sequencia is None or sequencia[1] != 14:
            return None
        return self._resultado(sequencia[0], [14])


class StraightFlush(EstrategiaCombinacao):
    categoria = Categoria.STRAIGHT_FLUSH

    def avaliar(self, cartas):
        sequencia = _sequencia(cartas)
        if not _flush(cartas) or sequencia is None:
            return None
        return self._resultado(sequencia[0], [sequencia[1]])


class Quadra(_EstrategiaDeGrupos):
    categoria = Categoria.QUADRA
    tamanhos_grupos = (4,)


class FullHouse(_EstrategiaDeGrupos):
    categoria = Categoria.FULL_HOUSE
    tamanhos_grupos = (3, 2)


class Flush(EstrategiaCombinacao):
    categoria = Categoria.FLUSH

    def avaliar(self, cartas):
        if not _flush(cartas):
            return None
        ordenadas = _ordenar(cartas)
        return self._resultado(ordenadas, [carta.peso for carta in ordenadas])


class Sequencia(EstrategiaCombinacao):
    categoria = Categoria.SEQUENCIA

    def avaliar(self, cartas):
        sequencia = _sequencia(cartas)
        if sequencia is None:
            return None
        return self._resultado(sequencia[0], [sequencia[1]])


class Trinca(_EstrategiaDeGrupos):
    categoria = Categoria.TRINCA
    tamanhos_grupos = (3,)


class DoisPares(_EstrategiaDeGrupos):
    categoria = Categoria.DOIS_PARES
    tamanhos_grupos = (2, 2)


class Par(_EstrategiaDeGrupos):
    categoria = Categoria.PAR
    tamanhos_grupos = (2,)


class CartaAlta(EstrategiaCombinacao):
    categoria = Categoria.CARTA_ALTA

    def avaliar(self, cartas):
        if not cartas:
            return None
        ordenadas = _ordenar(cartas)[:TAMANHO_MAO]
        return self._resultado(ordenadas, [carta.peso for carta in ordenadas])
