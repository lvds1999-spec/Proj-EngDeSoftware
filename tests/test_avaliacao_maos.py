"""US27 e US28 - Avaliação e comparação de mãos (padrão Strategy).

Testes unitários, sem banco e sem embaralhamento: as cartas são montadas à mão
com a notação ``"<valor><naipe>"``, em que o naipe é c (copas), o (ouros),
p (paus) ou e (espadas). Ex.: ``"Ac 10o"`` = Ás de copas e 10 de ouros.
"""
from functools import cmp_to_key

import pytest

from app.strategies.apuracao import (
    ApuracaoRodada,
    criar_apuracao_padrao,
    criar_estrategias_padrao,
)
from app.strategies.avaliador import AvaliadorDeMao
from app.strategies.combinacoes import (
    CartaAlta,
    DoisPares,
    EstrategiaCombinacao,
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
from app.strategies.mao import Carta, Categoria


NAIPES_ABREVIADOS = {"c": "copas", "o": "ouros", "p": "paus", "e": "espadas"}


def cartas(texto):
    return [
        Carta(simbolo[:-1], NAIPES_ABREVIADOS[simbolo[-1]])
        for simbolo in texto.split()
    ]


def avaliar(texto):
    return AvaliadorDeMao(criar_estrategias_padrao()).avaliar(cartas(texto))


def simbolos(resultado):
    inverso = {naipe: letra for letra, naipe in NAIPES_ABREVIADOS.items()}
    return " ".join(f"{carta.valor}{inverso[carta.naipe]}" for carta in resultado.cartas)


# ---------------------------------------------------------------------------
# Carta e categorias
# ---------------------------------------------------------------------------

def test_carta_rejeita_valor_ou_naipe_invalido():
    with pytest.raises(ValueError):
        Carta("1", "copas")
    with pytest.raises(ValueError):
        Carta("A", "estrelas")


def test_categorias_tem_a_forca_da_tabela():
    assert [categoria.forca for categoria in Categoria] == list(range(1, 11))
    assert Categoria.ROYAL_FLUSH.nome_exibicao == "Royal flush"
    assert Categoria.SEQUENCIA.nome_exibicao == "Sequência"


def test_todas_as_estrategias_implementam_a_interface():
    estrategias = criar_estrategias_padrao()

    assert len(estrategias) == 10
    assert all(isinstance(item, EstrategiaCombinacao) for item in estrategias)
    assert {item.categoria for item in estrategias} == set(Categoria)


# ---------------------------------------------------------------------------
# Uma classe de teste por estratégia
# ---------------------------------------------------------------------------

class TestRoyalFlush:
    estrategia = RoyalFlush()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("10c Ac Jc Kc Qc"))

        assert resultado.categoria == Categoria.ROYAL_FLUSH
        assert simbolos(resultado) == "Ac Kc Qc Jc 10c"
        assert resultado.desempate == (14,)

    @pytest.mark.parametrize("mao", [
        "Kc Qc Jc 10c 9c",   # straight flush que não chega ao Ás
        "Ac Kc Qc Jc 10o",   # sequência até o Ás, mas sem flush
        "Ac Kc Qc Jc 9c",    # flush com A-K-Q-J, sem o 10
        "Ac 2c 3c 4c 5c",    # straight flush com Ás baixo
    ])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestStraightFlush:
    estrategia = StraightFlush()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("5e 9e 7e 6e 8e"))

        assert resultado.categoria == Categoria.STRAIGHT_FLUSH
        assert simbolos(resultado) == "9e 8e 7e 6e 5e"

    def test_desempate_e_a_carta_mais_alta_e_o_as_baixo_vale_5(self):
        assert self.estrategia.avaliar(cartas("9e 8e 7e 6e 5e")).desempate == (9,)
        resultado = self.estrategia.avaliar(cartas("Ao 2o 3o 4o 5o"))
        assert resultado.desempate == (5,)
        assert simbolos(resultado) == "5o 4o 3o 2o Ao"

    @pytest.mark.parametrize("mao", [
        "9e 8e 7e 6e 2e",   # flush sem sequência
        "9e 8e 7e 6e 5c",   # sequência sem flush
        "9e 8e 7e 6e",      # 4 cartas em sequência do mesmo naipe
    ])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestQuadra:
    estrategia = Quadra()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("7c Kc 7o 7p 7e"))

        assert resultado.categoria == Categoria.QUADRA
        assert simbolos(resultado) == "7p 7o 7e 7c Kc"

    def test_desempate_e_a_quadra_e_depois_o_kicker(self):
        assert self.estrategia.avaliar(cartas("7c 7o 7p 7e Kc")).desempate == (7, 13)

    @pytest.mark.parametrize("mao", ["7c 7o 7p Kc Ke", "7c 7o Kp Kc 2e"])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestFullHouse:
    estrategia = FullHouse()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("4e Qc 4c Qo Qp"))

        assert resultado.categoria == Categoria.FULL_HOUSE
        assert simbolos(resultado) == "Qp Qo Qc 4e 4c"

    def test_desempate_e_a_trinca_e_depois_o_par(self):
        assert self.estrategia.avaliar(cartas("4e 4c 4o Ap Ae")).desempate == (4, 14)

    @pytest.mark.parametrize("mao", [
        "Qc Qo Qp 4e 5c",   # trinca sem par
        "Qc Qo 4p 4e 5c",   # dois pares
        "Qc Qo Qp Qe 5c",   # quadra
    ])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestFlush:
    estrategia = Flush()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("4o Ko 2o 10o 7o"))

        assert resultado.categoria == Categoria.FLUSH
        assert simbolos(resultado) == "Ko 10o 7o 4o 2o"

    def test_desempate_sao_as_5_cartas_da_maior_para_a_menor(self):
        assert self.estrategia.avaliar(cartas("4o Ko 2o 10o 7o")).desempate == (
            13, 10, 7, 4, 2
        )

    @pytest.mark.parametrize("mao", [
        "Ko 10o 7o 4o 2c",   # 4 do mesmo naipe
        "Ko 10o",            # todas do mesmo naipe, mas só 2 cartas
    ])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestSequencia:
    estrategia = Sequencia()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("7p 9c 5c 8o 6e"))

        assert resultado.categoria == Categoria.SEQUENCIA
        assert simbolos(resultado) == "9c 8o 7p 6e 5c"

    @pytest.mark.parametrize(("mao", "alta"), [
        ("9c 8o 7p 6e 5c", 9),
        ("Ac Ko Qp Je 10c", 14),   # Ás alto
        ("Ac 2o 3p 4e 5c", 5),     # Ás baixo: a carta mais alta é o 5
    ])
    def test_desempate_e_a_carta_mais_alta(self, mao, alta):
        assert self.estrategia.avaliar(cartas(mao)).desempate == (alta,)

    def test_as_baixo_fica_no_fim_da_sequencia(self):
        assert simbolos(self.estrategia.avaliar(cartas("Ac 2o 3p 4e 5c"))) == (
            "5c 4e 3p 2o Ac"
        )

    @pytest.mark.parametrize("mao", [
        "9c 8o 7p 6e 2c",    # 4 cartas em sequência
        "9c 8o 7p 6e",       # só 4 cartas
        "Qc Ko Ap 2e 3c",    # dando a volta
        "9c 9o 8p 7e 6c",    # par no lugar de uma carta da sequência
    ])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestTrinca:
    estrategia = Trinca()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("3c 8o Ke 8c 8p"))

        assert resultado.categoria == Categoria.TRINCA
        assert simbolos(resultado) == "8p 8o 8c Ke 3c"

    def test_desempate_e_a_trinca_e_depois_2_kickers(self):
        assert self.estrategia.avaliar(cartas("3c 8o Ke 8c 8p")).desempate == (8, 13, 3)

    @pytest.mark.parametrize("mao", ["8c 8o Kp Qe 3c", "8c 8o Kp Ke 3c"])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestDoisPares:
    estrategia = DoisPares()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("4p Ac Jc 4e Jo"))

        assert resultado.categoria == Categoria.DOIS_PARES
        assert simbolos(resultado) == "Jo Jc 4p 4e Ac"

    def test_desempate_e_par_maior_par_menor_e_kicker(self):
        assert self.estrategia.avaliar(cartas("4p Ac Jc 4e Jo")).desempate == (11, 4, 14)

    @pytest.mark.parametrize("mao", ["Jc Jo 4p 5e Ac", "Jc Qo 4p 5e Ac"])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestPar:
    estrategia = Par()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("Ap 3c 10o 7e 10c"))

        assert resultado.categoria == Categoria.PAR
        assert simbolos(resultado) == "10o 10c Ap 7e 3c"

    def test_desempate_e_o_par_e_depois_3_kickers(self):
        assert self.estrategia.avaliar(cartas("Ap 3c 10o 7e 10c")).desempate == (
            10, 14, 7, 3
        )

    def test_reconhece_par_com_as_2_cartas_da_variante_do_projeto(self):
        resultado = self.estrategia.avaliar(cartas("Ac Ae"))

        assert resultado.categoria == Categoria.PAR
        assert resultado.desempate == (14,)

    @pytest.mark.parametrize("mao", ["Ac Ko Qp Je 9c", "Ac Ko"])
    def test_rejeita_maos_parecidas(self, mao):
        assert self.estrategia.avaliar(cartas(mao)) is None


class TestCartaAlta:
    estrategia = CartaAlta()

    def test_reconhece(self):
        resultado = self.estrategia.avaliar(cartas("7c Jp Kc 9e Qo"))

        assert resultado.categoria == Categoria.CARTA_ALTA
        assert simbolos(resultado) == "Kc Qo Jp 9e 7c"

    def test_desempate_sao_as_cartas_da_maior_para_a_menor(self):
        assert self.estrategia.avaliar(cartas("7c Jp Kc 9e Qo")).desempate == (
            13, 12, 11, 9, 7
        )
        assert self.estrategia.avaliar(cartas("7o Ac")).desempate == (14, 7)

    def test_rejeita_mao_vazia(self):
        assert self.estrategia.avaliar([]) is None


# ---------------------------------------------------------------------------
# AvaliadorDeMao (contexto)
# ---------------------------------------------------------------------------

class TestAvaliadorDeMao:
    def test_testa_as_estrategias_da_mais_forte_para_a_mais_fraca(self):
        avaliador = AvaliadorDeMao(list(reversed(criar_estrategias_padrao())))

        categorias = [estrategia.categoria for estrategia in avaliador.estrategias]
        assert categorias == sorted(Categoria, reverse=True)

    def test_full_house_vence_a_trinca_e_o_par_que_ele_contem(self):
        resultado = avaliar("Kc Ko Kp 2e 2c")

        assert resultado.categoria == Categoria.FULL_HOUSE
        assert resultado.desempate == (13, 2)

    @pytest.mark.parametrize(("mao", "categoria"), [
        ("Ac Kc Qc Jc 10c", Categoria.ROYAL_FLUSH),
        ("9e 8e 7e 6e 5e", Categoria.STRAIGHT_FLUSH),
        ("7c 7o 7p 7e Kc", Categoria.QUADRA),
        ("Qc Qo Qp 4e 4c", Categoria.FULL_HOUSE),
        ("Ko 10o 7o 4o 2o", Categoria.FLUSH),
        ("9c 8o 7p 6e 5c", Categoria.SEQUENCIA),
        ("8c 8o 8p Ke 3c", Categoria.TRINCA),
        ("Jc Jo 4p 4e Ac", Categoria.DOIS_PARES),
        ("10c 10o Ap 7e 3c", Categoria.PAR),
        ("Kc Qo Jp 9e 7c", Categoria.CARTA_ALTA),
    ])
    def test_reconhece_cada_uma_das_10_combinacoes(self, mao, categoria):
        assert avaliar(mao).categoria == categoria

    def test_usa_somente_as_estrategias_injetadas(self):
        avaliador = AvaliadorDeMao([CartaAlta(), Par()])

        assert avaliador.avaliar(cartas("Kc Ko Kp 2e 2c")).categoria == Categoria.PAR

    def test_escolhe_a_melhor_mao_de_5_entre_7_cartas(self):
        resultado = avaliar("2p 9c Jc 3o Kc 4e Ac")

        assert resultado.categoria == Categoria.CARTA_ALTA
        assert simbolos(resultado) == "Ac Kc Jc 9c 4e"

    def test_royal_flush_e_reconhecido_antes_do_straight_flush(self):
        resultado = avaliar("9c Ac Kc 2o Qc Jc 10c")

        assert resultado.categoria == Categoria.ROYAL_FLUSH

    def test_duas_trincas_em_7_cartas_formam_full_house(self):
        resultado = avaliar("9c 9o 9p 5e 5c 5o 2p")

        assert resultado.categoria == Categoria.FULL_HOUSE
        assert resultado.desempate == (9, 5)

    def test_tres_pares_em_7_cartas_viram_dois_pares_com_o_melhor_kicker(self):
        resultado = avaliar("Ac Ao Kp Ke Qc Qo 2p")

        assert resultado.categoria == Categoria.DOIS_PARES
        assert resultado.desempate == (14, 13, 12)

    def test_flush_e_sequencia_separados_resultam_em_flush(self):
        # Flush de copas (K-J-9-5-2) e sequência 9-10-J-Q-K com naipes variados.
        resultado = avaliar("2c 5c 9c Jc Kc 10o Qp")

        assert resultado.categoria == Categoria.FLUSH
        assert resultado.desempate == (13, 11, 9, 5, 2)

    def test_as_baixo_em_7_cartas(self):
        resultado = avaliar("Ac 2o 3p 4e 5c Kc 9o")

        assert resultado.categoria == Categoria.SEQUENCIA
        assert resultado.desempate == (5,)

    def test_prefere_a_sequencia_mais_alta_ao_as_baixo(self):
        assert avaliar("Ac 2o 3p 4e 5c 6o").desempate == (6,)

    def test_as_alto_em_7_cartas(self):
        resultado = avaliar("Ac Ko Qp Je 10c 2o 3p")

        assert resultado.categoria == Categoria.SEQUENCIA
        assert resultado.desempate == (14,)

    def test_nao_existe_sequencia_dando_a_volta(self):
        resultado = avaliar("Qc Ko Ap 2e 3c 7o 9p")

        assert resultado.categoria == Categoria.CARTA_ALTA
        assert resultado.desempate == (14, 13, 12, 9, 7)

    def test_com_5_cartas_ou_menos_avalia_as_cartas_disponiveis(self):
        assert avaliar("Ac Ae").categoria == Categoria.PAR
        assert avaliar("Ac 7e").desempate == (14, 7)

    def test_rejeita_mao_vazia_e_avaliador_sem_estrategias(self):
        with pytest.raises(ValueError):
            avaliar("")
        with pytest.raises(ValueError):
            AvaliadorDeMao([])

    def test_falha_se_nenhuma_estrategia_reconhecer_a_mao(self):
        with pytest.raises(ValueError):
            AvaliadorDeMao([Par()]).avaliar(cartas("Ac 7e"))


# ---------------------------------------------------------------------------
# ComparadorDeMaos
# ---------------------------------------------------------------------------

def vence(mao_a, mao_b):
    comparador = ComparadorDeMaos()
    a, b = avaliar(mao_a), avaliar(mao_b)
    return comparador.comparar(a, b) > 0 and comparador.comparar(b, a) < 0


class TestComparadorDeMaos:
    @pytest.mark.parametrize(("mais_forte", "mais_fraca"), [
        ("Ac Kc Qc Jc 10c", "9e 8e 7e 6e 5e"),     # royal flush > straight flush
        ("9e 8e 7e 6e 5e", "Ac Ao Ap Ae Kc"),      # straight flush > quadra
        ("2c 2o 2p 2e 3c", "Ac Ao Ap Ke Kc"),      # quadra > full house
        ("2c 2o 2p 3e 3c", "Ac Kc Qc Jc 9c"),      # full house > flush
        ("7o 5o 4o 3o 2o", "Ac Ko Qp Je 10c"),     # flush > sequência
        ("Ac 2o 3p 4e 5c", "Ac Ao Ap Ke Qc"),      # sequência > trinca
        ("2c 2o 2p 4e 5c", "Ac Ao Kp Ke Qc"),      # trinca > dois pares
        ("3c 3o 2p 2e 4c", "Ac Ao Kp Qe Jc"),      # dois pares > par
        ("2c 2o 3p 4e 5c", "Ac Ko Qp Je 9c"),      # par > carta alta
    ])
    def test_categoria_mais_forte_vence(self, mais_forte, mais_fraca):
        assert vence(mais_forte, mais_fraca)

    def test_mesma_categoria_decidida_pelo_valor(self):
        assert vence("Kc Ko 2p 3e 4c", "Qc Qo Ap Ke Jc")

    def test_mesmo_par_decidido_pelo_kicker(self):
        assert vence("Ac Ao Kp 3e 2c", "Ae Ap Qc Jo 10p")
        assert vence("Ac Ao Kp 9e 3c", "Ae Ap Kc 9o 2p")   # último kicker

    def test_dois_pares_decididos_pelo_par_menor_e_depois_pelo_kicker(self):
        assert vence("Kc Ko 9p 9e 2c", "Ke Kp 8c 8o Ap")
        assert vence("Kc Ko 9p 9e Ac", "Ke Kp 9c 9o Qp")

    def test_full_house_decidido_pela_trinca_antes_do_par(self):
        assert vence("9c 9o 9p 2e 2c", "8c 8o 8p Ae Ac")
        # Mesma trinca: o par decide.
        assert vence("9c 9o 9p Ke Kc", "9e 9c 9o Qp Qc")

    def test_quadra_decidida_pelo_kicker(self):
        assert vence("7c 7o 7p 7e Kc", "7c 7o 7p 7e Qc")

    def test_trinca_decidida_pelos_kickers(self):
        assert vence("8c 8o 8p Ke 4c", "8c 8o 8p Ke 3c")

    def test_flush_e_carta_alta_decididos_carta_a_carta(self):
        assert vence("Ko Jo 7o 4o 3o", "Kc Jc 7c 4c 2c")
        assert vence("Ac Qo 9p 5e 3c", "Ae Qp 9c 4o 3p")

    def test_sequencia_as_baixo_perde_para_2_a_6(self):
        assert vence("2c 3o 4p 5e 6c", "Ac 2o 3p 4e 5c")

    def test_straight_flush_decidido_pela_carta_mais_alta(self):
        assert vence("2c 3c 4c 5c 6c", "Ao 2o 3o 4o 5o")

    def test_empate_exato(self):
        comparador = ComparadorDeMaos()
        a = avaliar("Ac Ko Qp Je 9c")
        b = avaliar("Ae Kc Qo Jp 9e")

        assert comparador.comparar(a, b) == 0
        assert comparador(a, b) == 0

    def test_pode_ordenar_com_cmp_to_key(self):
        maos = [avaliar("Ac Ko"), avaliar("2c 2o"), avaliar("Kc Qo")]

        ordenadas = sorted(maos, key=cmp_to_key(ComparadorDeMaos()), reverse=True)

        assert [mao.categoria for mao in ordenadas] == [
            Categoria.PAR, Categoria.CARTA_ALTA, Categoria.CARTA_ALTA
        ]
        assert ordenadas[1].desempate == (14, 13)


# ---------------------------------------------------------------------------
# ApuracaoRodada
# ---------------------------------------------------------------------------

class TestApuracaoRodada:
    apuracao = criar_apuracao_padrao()

    def test_com_3_jogadores_devolve_o_vencedor_e_a_combinacao_de_cada_um(self):
        resultado = self.apuracao.apurar({
            1: cartas("Kc Ko 4p 4e 9c"),
            2: cartas("2o 3o 4o 5o 6o"),
            3: cartas("Ap Ae Ac 7o 2c"),
        })

        assert resultado.vencedores == (2,)
        assert {jogador: mao.categoria for jogador, mao in resultado.maos.items()} == {
            1: Categoria.DOIS_PARES,
            2: Categoria.STRAIGHT_FLUSH,
            3: Categoria.TRINCA,
        }

    def test_empate_devolve_todos_os_empatados(self):
        resultado = self.apuracao.apurar({
            1: cartas("Ac Ko Qp Je 9c"),
            2: cartas("Kc Qo Jp 9e 2c"),
            3: cartas("Ae Kc Qo Jp 9e"),
        })

        assert resultado.vencedores == (1, 3)

    def test_regressao_carta_alta_alta_perde_para_par_de_2(self):
        carta_alta = cartas("Kc Qo Jp 9e 7c")
        par_de_2 = cartas("2c 2o 3p 4e 5c")
        # Pela soma antiga, a carta alta venceria (52 contra 16).
        assert sum(c.peso for c in carta_alta) > sum(c.peso for c in par_de_2)

        resultado = self.apuracao.apurar({1: carta_alta, 2: par_de_2})

        assert resultado.vencedores == (2,)
        assert resultado.maos[2].categoria == Categoria.PAR

    def test_usa_o_avaliador_e_o_comparador_injetados(self):
        apuracao = ApuracaoRodada(AvaliadorDeMao([CartaAlta()]), ComparadorDeMaos())

        resultado = apuracao.apurar({1: cartas("2c 2o"), 2: cartas("Ac 3o")})

        # Sem a estratégia de par, o par de 2 é só uma carta alta e perde.
        assert resultado.vencedores == (2,)

    def test_rejeita_rodada_sem_jogadores(self):
        with pytest.raises(ValueError):
            self.apuracao.apurar({})
