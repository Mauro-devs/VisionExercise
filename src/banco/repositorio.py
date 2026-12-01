from sqlalchemy import select

from src.banco.base import abrir_sessao
from src.banco.modelos import Treino
from src.desempenho import ResultadoTreino


def salvar_treino(resultado: ResultadoTreino) -> int:

    treino = Treino(
        data=resultado.data,
        exercicio=resultado.exercicio,
        modo=resultado.modo,
        repeticoes=resultado.repeticoes,
        duracao_s=resultado.duracao_s,
        intervalo_medio_s=resultado.intervalo_medio_s,
        consistencia=resultado.consistencia,
        intervalos_s=resultado.intervalos_s,
        meta_repeticoes=resultado.meta.repeticoes if resultado.meta else None,
        meta_consistencia=resultado.meta.consistencia if resultado.meta else None,
        meta_atingida=resultado.meta_atingida,
    )

    with abrir_sessao() as sessao:
        sessao.add(treino)
        sessao.commit()
        return treino.id


def listar_treinos(limite: int, exercicio: str | None = None) -> list[Treino]:
    """Os treinos mais recentes primeiro."""

    consulta = select(Treino).order_by(Treino.data.desc()).limit(limite)

    if exercicio:
        consulta = consulta.where(Treino.exercicio == exercicio)

    with abrir_sessao() as sessao:
        return list(sessao.scalars(consulta))


def melhor_consistencia(exercicio: str) -> float | None:
    """Recorde de consistencia anterior no exercicio (para comparar com o treino atual)."""

    consulta = select(Treino.consistencia).where(Treino.exercicio == exercicio, Treino.consistencia.is_not(None)) \
        .order_by(Treino.consistencia.desc()).limit(1)

    with abrir_sessao() as sessao:
        return sessao.scalar(consulta)
