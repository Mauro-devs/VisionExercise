from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ_PROJETO = Path(__file__).resolve().parent.parent


class Configuracoes(BaseSettings):
    """Configuracoes lidas do ambiente ou do arquivo .env (todas com prefixo VISION_)."""

    model_config = SettingsConfigDict(env_file=RAIZ_PROJETO / ".env", env_prefix="VISION_", extra="ignore")

    # Caminho do arquivo SQLite; relativo a raiz do projeto quando nao for absoluto
    caminho_banco: Path = Path("dados/treinos.db")

    # Quantos intervalos entre repeticoes sao necessarios para calcular a consistencia (2 = a partir da 3a repeticao)
    min_intervalos_consistencia: int = Field(default=2, ge=2)

    # Valores sugeridos no modo meta
    meta_repeticoes_padrao: int = Field(default=10, ge=1)
    meta_consistencia_padrao: int = Field(default=80, ge=1, le=100)

    # Efeitos sonoros ligados ao abrir (a tecla S liga/desliga durante o treino) e volume de 0 a 1
    sons_ativos: bool = True
    volume_sons: float = Field(default=0.4, ge=0, le=1)

    # Quantos treinos aparecem no historico
    limite_historico: int = Field(default=10, ge=1)

    @property
    def arquivo_banco(self) -> Path:
        return self.caminho_banco if self.caminho_banco.is_absolute() else RAIZ_PROJETO / self.caminho_banco

    @property
    def url_banco(self) -> str:
        return f"sqlite:///{self.arquivo_banco}"


@lru_cache
def obter_configuracoes() -> Configuracoes:
    return Configuracoes()
