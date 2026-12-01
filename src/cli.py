from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.prompt import IntPrompt, Prompt

from src.config import obter_configuracoes
from src.desempenho import Meta

app = typer.Typer(add_completion=False, help="Conta repeticoes de agachamento e flexao e mede a consistencia do ritmo.")
console = Console()

OPCOES_EXERCICIO = {"1": "agachamento", "2": "flexao", "3": None}


@app.callback(invoke_without_command=True)
def principal(
    ctx: typer.Context,
    fonte: Annotated[str, typer.Option(help="Indice da webcam (ex.: 0) ou caminho de um video.")] = "0",
    exercicio: Annotated[Optional[str], typer.Option(help="Ja comeca neste exercicio: agachamento ou flexao.")] = None,
    sem_espelho: Annotated[bool, typer.Option("--sem-espelho", help="Nao espelha a imagem da webcam.")] = False,
    sem_cli: Annotated[bool, typer.Option("--sem-cli", help="Pula o menu: so abre a camera, com o desempenho no video.")] = False,
):
    """Sem comando, abre o menu do treino (ou so a camera com --sem-cli)."""

    if ctx.invoked_subcommand is not None:
        return

    from src.exercicios import EXERCICIOS

    if exercicio is not None and exercicio not in EXERCICIOS:
        raise typer.BadParameter(f"escolha entre: {', '.join(EXERCICIOS)}", param_hint="--exercicio")

    if sem_cli:
        from src.app import executar

        executar(fonte, exercicio, sem_espelho)
        return

    _menu(fonte, exercicio, sem_espelho)


@app.command()
def historico(
    exercicio: Annotated[Optional[str], typer.Option(help="Filtra por exercicio.")] = None,
    limite: Annotated[Optional[int], typer.Option(min=1, help="Quantos treinos mostrar.")] = None,
):
    """Mostra os treinos anteriores e a evolucao da consistencia."""

    _mostrar_historico(exercicio, limite)


def _menu(fonte, exercicio, sem_espelho):

    while True:
        console.print("\n[bold cyan]VisionExercise[/bold cyan]")
        console.print("  [bold]1[/bold] Treino livre (conta repeticoes e acompanha o desempenho)")
        console.print("  [bold]2[/bold] Modo meta (define repeticoes e % de consistencia)")
        console.print("  [bold]3[/bold] Historico")
        console.print("  [bold]4[/bold] Sair")

        opcao = Prompt.ask("Escolha", choices=["1", "2", "3", "4"], default="1")

        if opcao == "4":
            return

        if opcao == "3":
            _mostrar_historico(None, None)
            continue

        meta = _perguntar_meta() if opcao == "2" else None
        exercicio_escolhido = exercicio or _perguntar_exercicio()

        console.print("\n[dim]Abrindo a camera... (B troca o exercicio e encerra o atual, Q termina o treino)[/dim]")
        _treinar(fonte, exercicio_escolhido, sem_espelho, meta)


def _perguntar_exercicio():

    console.print("\n  [bold]1[/bold] Agachamento\n  [bold]2[/bold] Flexao\n  [bold]3[/bold] Escolher por gesto na camera")
    return OPCOES_EXERCICIO[Prompt.ask("Exercicio", choices=list(OPCOES_EXERCICIO), default="3")]


def _perguntar_meta():

    configuracoes = obter_configuracoes()
    repeticoes = IntPrompt.ask("Meta de repeticoes", default=configuracoes.meta_repeticoes_padrao)
    consistencia = IntPrompt.ask("Meta de consistencia (%)", default=configuracoes.meta_consistencia_padrao)

    return Meta(max(1, repeticoes), min(100, max(1, consistencia)))


def _treinar(fonte, exercicio, sem_espelho, meta):

    # Importado aqui: o MediaPipe demora para carregar e o menu/historico nao precisam dele
    from src.app import executar
    from src.banco.repositorio import melhor_consistencia
    from src.relatorios import painel_resumo

    # O recorde precisa ser lido antes do treino ser salvo, senao ele se compararia consigo mesmo
    recordes = {nome: melhor_consistencia(nome) for nome in ("agachamento", "flexao")}

    resultados = executar(fonte, exercicio, sem_espelho, meta)

    if not resultados:
        console.print("[yellow]Nenhuma repeticao registrada, nada foi salvo.[/yellow]")
        return

    for resultado in resultados:
        console.print(painel_resumo(resultado, recordes.get(resultado.exercicio)))


def _mostrar_historico(exercicio, limite):

    from src.banco.repositorio import listar_treinos
    from src.relatorios import grafico_evolucao, tabela_historico

    treinos = listar_treinos(limite or obter_configuracoes().limite_historico, exercicio)

    if not treinos:
        console.print("[yellow]Nenhum treino salvo ainda.[/yellow]")
        return

    console.print(tabela_historico(treinos))
    console.print(grafico_evolucao(treinos))
