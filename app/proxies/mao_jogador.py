"""Acesso às cartas privadas de um jogador (padrão Proxy de proteção).

Participantes do padrão:

- ``MaoJogador``: interface comum de acesso à mão.
- ``MaoJogadorReal``: objeto real, que lê do banco somente as cartas do dono.
- ``MaoJogadorProxy``: proxy de proteção. Só cria e consulta o objeto real
  quando o solicitante é o dono da mão e participa da partida.
"""
from abc import ABC, abstractmethod


class AcessoNegadoError(Exception):
    """O solicitante não tem permissão para ver a mão pedida."""

    def __init__(self, mensagem):
        super().__init__(mensagem)
        self.mensagem = mensagem


class MaoJogador(ABC):
    """Interface de acesso às cartas privadas de um jogador numa partida."""

    def __init__(self, partida_id, dono_id):
        self.partida_id = partida_id
        self.dono_id = dono_id

    @abstractmethod
    def obter_cartas(self):
        """Retorna as cartas da mão como lista de ``{"valor", "naipe"}``."""


class MaoJogadorReal(MaoJogador):
    """Lê do banco as cartas do dono da mão, e somente as dele."""

    def __init__(self, model, partida_id, dono_id):
        super().__init__(partida_id, dono_id)
        self._model = model

    def obter_cartas(self):
        registros = self._model.listar_cartas_do_jogador(
            self.partida_id, self.dono_id
        )
        # Copia só os campos públicos da carta; o registro do banco não sai daqui.
        return [
            {"valor": registro["valor"], "naipe": registro["naipe"]}
            for registro in registros
        ]


class MaoJogadorProxy(MaoJogador):
    """Proxy de proteção: libera a mão apenas ao dono que está na partida."""

    MENSAGEM_OUTRO_JOGADOR = "Um jogador só pode visualizar as próprias cartas."
    MENSAGEM_FORA_DA_PARTIDA = "Jogador não participa desta partida."

    def __init__(self, model, partida_id, dono_id, solicitante_id):
        super().__init__(partida_id, dono_id)
        self._model = model
        self._solicitante_id = solicitante_id
        self._mao_real = None

    def obter_cartas(self):
        self._verificar_acesso()
        if self._mao_real is None:
            self._mao_real = MaoJogadorReal(
                self._model, self.partida_id, self.dono_id
            )
        return self._mao_real.obter_cartas()

    def _verificar_acesso(self):
        if self._solicitante_id != self.dono_id:
            raise AcessoNegadoError(self.MENSAGEM_OUTRO_JOGADOR)
        if not self._model.jogador_participa(self.partida_id, self._solicitante_id):
            raise AcessoNegadoError(self.MENSAGEM_FORA_DA_PARTIDA)
