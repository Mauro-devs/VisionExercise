from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.banco.base import Base


class Treino(Base):
    __tablename__ = "treinos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
    exercicio: Mapped[str] = mapped_column(String(30))
    modo: Mapped[str] = mapped_column(String(10))  # "livre" ou "meta"
    repeticoes: Mapped[int] = mapped_column(Integer)
    duracao_s: Mapped[float] = mapped_column(Float)
    intervalo_medio_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    consistencia: Mapped[float | None] = mapped_column(Float, nullable=True)
    intervalos_s: Mapped[list[float]] = mapped_column(JSON, default=list)
    meta_repeticoes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta_consistencia: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta_atingida: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
