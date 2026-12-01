import statistics
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Meta:
    """Objetivo do modo meta. Bater a meta nao encerra o treino."""

    repeticoes: int
    consistencia: int  # em %


class AnalisadorDesempenho:
    """Mede a consistencia pelo tempo entre repeticoes: quanto mais regular o ritmo, melhor (rapidez nao pontua)."""

    def __init__(self, min_intervalos=2):
        self.min_intervalos = min_intervalos
        self.intervalos_s: list[float] = []
        self.repeticoes = 0
        self.inicio_ms = None
        self.ultimo_ms = None
        self._ultima_repeticao_ms = None

    def iniciar(self, timestamp_ms):
        """Zera tudo e marca o inicio do treino."""

        self.intervalos_s.clear()
        self.repeticoes = 0
        self.inicio_ms = timestamp_ms
        self.ultimo_ms = timestamp_ms
        self._ultima_repeticao_ms = None

    def interromper(self):
        """Pausa/perda do corpo: o tempo parado nao pode virar um intervalo gigante entre duas repeticoes."""

        self._ultima_repeticao_ms = None

    def marcar_tempo(self, timestamp_ms):
        self.ultimo_ms = timestamp_ms

    def registrar_repeticao(self, timestamp_ms):

        self.repeticoes += 1
        self.ultimo_ms = timestamp_ms

        if self._ultima_repeticao_ms is not None:
            self.intervalos_s.append((timestamp_ms - self._ultima_repeticao_ms) / 1000)

        self._ultima_repeticao_ms = timestamp_ms

    @property
    def ultimo_intervalo_s(self):
        return self.intervalos_s[-1] if self.intervalos_s else None

    @property
    def intervalo_medio_s(self):
        return statistics.fmean(self.intervalos_s) if self.intervalos_s else None

    @property
    def desvio_s(self):
        return statistics.pstdev(self.intervalos_s) if len(self.intervalos_s) >= 2 else None

    @property
    def consistencia(self):
        """Consistencia de 0 a 100: 100 - coeficiente de variacao (desvio / media) em %. None se faltarem dados."""

        if len(self.intervalos_s) < self.min_intervalos:
            return None

        media = self.intervalo_medio_s
        if media <= 0:
            return None

        return max(0.0, 100 * (1 - self.desvio_s / media))

    @property
    def duracao_s(self):
        if self.inicio_ms is None or self.ultimo_ms is None:
            return 0.0
        return max(0.0, (self.ultimo_ms - self.inicio_ms) / 1000)

    def meta_atingida(self, meta):
        if meta is None:
            return None
        consistencia = self.consistencia
        return self.repeticoes >= meta.repeticoes and consistencia is not None and consistencia >= meta.consistencia


@dataclass
class ResultadoTreino:
    """Resumo de um treino encerrado (e o que vai para o banco)."""

    exercicio: str
    modo: str  # "livre" ou "meta"
    repeticoes: int
    duracao_s: float
    intervalos_s: list[float]
    intervalo_medio_s: float | None
    consistencia: float | None
    meta: Meta | None = None
    meta_atingida: bool | None = None
    data: datetime = field(default_factory=datetime.now)


def montar_resultado(exercicio, analisador, meta) -> ResultadoTreino:
    return ResultadoTreino(
        exercicio=exercicio,
        modo="meta" if meta else "livre",
        repeticoes=analisador.repeticoes,
        duracao_s=analisador.duracao_s,
        intervalos_s=list(analisador.intervalos_s),
        intervalo_medio_s=analisador.intervalo_medio_s,
        consistencia=analisador.consistencia,
        meta=meta,
        meta_atingida=analisador.meta_atingida(meta),
    )
