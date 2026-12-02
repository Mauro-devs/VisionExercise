from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, TaskProgressColumn, TextColumn, TimeRemainingColumn
from rich.prompt import IntPrompt, Prompt

from src.config import RAIZ_PROJETO, obter_configuracoes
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
    video: Annotated[Optional[Path], typer.Option("--video", exists=True, dir_okay=False,
                     help="Analisa este video (sem janela) e gera um novo video com os desenhos.")] = None,
    saida: Annotated[Optional[Path], typer.Option("--saida", help="Onde salvar o video gerado por --video (padrao: videos/analisados/).")] = None,
):
    """Sem comando, abre o menu do treino (ou so a camera com --sem-cli)."""

    if ctx.invoked_subcommand is not None:
        return

    from src.exercicios import EXERCICIOS

    if exercicio is not None and exercicio not in EXERCICIOS:
        raise typer.BadParameter(f"escolha entre: {', '.join(EXERCICIOS)}", param_hint="--exercicio")

    if video is not None:
        if sem_cli:
            raise typer.BadParameter("--sem-cli nao se combina com --video", param_hint="--video")
        _analisar_video(video, saida, exercicio)
        return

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


def _perguntar_exercicio(permitir_gesto=True):

    console.print("\n  [bold]1[/bold] Agachamento\n  [bold]2[/bold] Flexao")

    if not permitir_gesto:
        return OPCOES_EXERCICIO[Prompt.ask("Exercicio", choices=["1", "2"])]

    console.print("  [bold]3[/bold] Escolher por gesto na camera")
    return OPCOES_EXERCICIO[Prompt.ask("Exercicio", choices=list(OPCOES_EXERCICIO), default="3")]


def _perguntar_meta():

    configuracoes = obter_configuracoes()
    repeticoes = IntPrompt.ask("Meta de repeticoes", default=configuracoes.meta_repeticoes_padrao)
    consistencia = IntPrompt.ask("Meta de consistencia (%)", default=configuracoes.meta_consistencia_padrao)

    return Meta(max(1, repeticoes), min(100, max(1, consistencia)))


def _treinar(fonte, exercicio, sem_espelho, meta, **opcoes_executar):

    # Importado aqui: o MediaPipe demora para carregar e o menu/historico nao precisam dele
    from src.app import executar
    from src.banco.repositorio import melhor_consistencia
    from src.relatorios import painel_resumo

    # O recorde precisa ser lido antes do treino ser salvo, senao ele se compararia consigo mesmo
    recordes = {nome: melhor_consistencia(nome) for nome in ("agachamento", "flexao")}

    resultados = executar(fonte, exercicio, sem_espelho, meta, **opcoes_executar)

    if not resultados:
        console.print("[yellow]Nenhuma repeticao registrada, nada foi salvo.[/yellow]")
        return False

    for resultado in resultados:
        console.print(painel_resumo(resultado, recordes.get(resultado.exercicio)))

    return True


def _analisar_video(video, saida, exercicio):

    exercicio = exercicio or _perguntar_exercicio(permitir_gesto=False)
    modo = Prompt.ask("Modo", choices=["livre", "meta"], default="livre")
    meta = _perguntar_meta() if modo == "meta" else None

    saida = saida or RAIZ_PROJETO / "videos" / "analisados" / f"{video.stem}_analisado.mp4"

    console.print(f"\n[dim]Analisando {video}... (sem janela, o mais rapido possivel)[/dim]")

    with Progress(TextColumn("[progress.description]{task.description}"), BarColumn(), TaskProgressColumn(),
                  TimeRemainingColumn(), console=console) as progresso:
        tarefa = progresso.add_task("Processando", total=None)

        def atualizar(lidos, total):
            progresso.update(tarefa, completed=lidos, total=total or None)

        salvou = _treinar(str(video), exercicio, False, meta, arquivo_saida=saida, ao_progresso=atualizar)

    console.print(f"\nVideo gerado: [bold]{saida}[/bold]")

    if not salvou:
        console.print("[dim]O video foi gerado, mas sem repeticoes contadas: confira o exercicio escolhido.[/dim]")


def _mostrar_historico(exercicio, limite):

    from src.banco.repositorio import listar_treinos
    from src.relatorios import grafico_evolucao, tabela_historico

    treinos = listar_treinos(limite or obter_configuracoes().limite_historico, exercicio)

    if not treinos:
        console.print("[yellow]Nenhum treino salvo ainda.[/yellow]")
        return

    console.print(tabela_historico(treinos))
    console.print(grafico_evolucao(treinos))
