from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.config import obter_configuracoes


class Base(DeclarativeBase):
    pass


@lru_cache
def _fabrica_sessoes() -> sessionmaker:
    configuracoes = obter_configuracoes()

    # O SQLite nao cria a pasta sozinho
    configuracoes.arquivo_banco.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(configuracoes.url_banco)

    # Importar aqui registra os modelos no Base antes de criar as tabelas
    from src.banco import modelos  # noqa: F401

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


def abrir_sessao() -> Session:
    return _fabrica_sessoes()()
