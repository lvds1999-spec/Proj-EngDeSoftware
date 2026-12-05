"""US28 - Comparação de mãos já avaliadas."""


class ComparadorDeMaos:
    """Compara dois ``ResultadoMao``: primeiro a categoria, depois o desempate.

    Os valores de desempate de cada estratégia já vêm na ordem das regras
    (ex.: full house = trinca, par; par = par, 3 kickers), então a comparação
    é posição a posição. ``comparar`` segue o contrato de ``Comparator``:
    negativo se ``a`` perde, zero em empate exato, positivo se ``a`` vence.
    Pode ser usado com ``functools.cmp_to_key(ComparadorDeMaos())``.
    """

    @staticmethod
    def chave(resultado):
        return (resultado.categoria.forca, tuple(resultado.desempate))

    def comparar(self, a, b):
        chave_a, chave_b = self.chave(a), self.chave(b)
        return (chave_a > chave_b) - (chave_a < chave_b)

    def __call__(self, a, b):
        return self.comparar(a, b)
