from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, TaskProgressColumn, TextColumn, TimeRemainingColumn
from rich.prompt import Prompt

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


VOLTAR = object()


def _escolher(titulo, opcoes, padrao=None):
    """Mostra as opcoes numeradas mais '0 Voltar'. Devolve a chave escolhida ou VOLTAR."""

    console.print()
    for chave, texto in opcoes.items():
        console.print(f"  [bold]{chave}[/bold] {texto}")
    console.print("  [bold]0[/bold] Voltar")

    escolha = Prompt.ask(titulo, choices=[*opcoes, "0"], default=padrao)
    return VOLTAR if escolha == "0" else escolha


def _perguntar_inteiro(titulo, padrao, minimo, maximo):
    """Pergunta um numero inteiro; digitar 0 volta."""

    while True:
        texto = Prompt.ask(f"{titulo} (0 = voltar)", default=str(padrao))

        if texto.strip() == "0":
            return VOLTAR

        if texto.strip().isdigit() and minimo <= int(texto) <= maximo:
            return int(texto)

        console.print(f"[red]Digite um numero de {minimo} a {maximo}.[/red]")


def _percorrer(passos):
    """Roda as perguntas em ordem; 'Voltar' refaz a anterior. Devolve as respostas, ou None se voltar da primeira.

    Cada passo e (nome, funcao(respostas), ativo(respostas)); os inativos sao pulados nos dois sentidos.
    """

    respostas = {}
    i = 0

    while i < len(passos):
        nome, perguntar, ativo = passos[i]

        if not ativo(respostas):
            i += 1
            continue

        resposta = perguntar(respostas)

        if resposta is not VOLTAR:
            respostas[nome] = resposta
            i += 1
            continue

        i -= 1
        while i >= 0 and not passos[i][2](respostas):
            i -= 1

        if i < 0:
            return None

    return respostas


def _passos_meta():
    """Perguntas do modo meta: o segundo passo so aparece depois do primeiro."""

    configuracoes = obter_configuracoes()

    return [
        ("meta_repeticoes", lambda r: _perguntar_inteiro("Meta de repeticoes", configuracoes.meta_repeticoes_padrao, 1, 999),
         lambda r: True),
        ("meta_consistencia", lambda r: _perguntar_inteiro("Meta de consistencia (%)", configuracoes.meta_consistencia_padrao, 1, 100),
         lambda r: True),
    ]


def _meta_das_respostas(respostas):
    if "meta_repeticoes" not in respostas:
        return None
    return Meta(respostas["meta_repeticoes"], respostas["meta_consistencia"])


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

        passos = _passos_meta() if opcao == "2" else []
        passos.append(("exercicio", lambda r: _perguntar_exercicio(), lambda r: exercicio is None))

        respostas = _percorrer(passos)

        if respostas is None:
            continue  # voltou para o menu

        console.print("\n[dim]Abrindo a camera... (B troca o exercicio e encerra o atual, Q termina o treino)[/dim]")
        _treinar(fonte, exercicio or respostas.get("exercicio"), sem_espelho, _meta_das_respostas(respostas))


def _perguntar_exercicio(permitir_gesto=True):
    """Devolve o nome do exercicio, None (escolher por gesto na camera) ou VOLTAR."""

    opcoes = {"1": "Agachamento", "2": "Flexao"}

    if permitir_gesto:
        opcoes["3"] = "Escolher por gesto na camera"

    escolha = _escolher("Exercicio", opcoes, padrao="3" if permitir_gesto else None)
    return escolha if escolha is VOLTAR else OPCOES_EXERCICIO[escolha]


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

    from src.sons import ffmpeg_disponivel

    com_ffmpeg = ffmpeg_disponivel()

    passos = [
        ("exercicio", lambda r: _perguntar_exercicio(permitir_gesto=False), lambda r: exercicio is None),
        ("modo", lambda r: _escolher("Modo", {"1": "Treino livre", "2": "Modo meta"}, padrao="1"), lambda r: True),
        *[(nome, perguntar, lambda r: r["modo"] == "2") for nome, perguntar, _ in _passos_meta()],
        ("som", lambda r: _escolher("Som no video", {"1": "Com som (os mesmos efeitos da webcam)", "2": "Sem som"}, padrao="1"),
         lambda r: com_ffmpeg),
    ]

    respostas = _percorrer(passos)

    if respostas is None:
        return

    if not com_ffmpeg:
        console.print("[yellow]ffmpeg nao encontrado: o video sera gerado sem som.[/yellow]")

    exercicio = exercicio or respostas["exercicio"]
    com_som = respostas.get("som") == "1"
    saida = saida or RAIZ_PROJETO / "videos" / "analisados" / f"{video.stem}_analisado.mp4"

    console.print(f"\n[dim]Analisando {video}... (sem janela, o mais rapido possivel)[/dim]")

    with Progress(TextColumn("[progress.description]{task.description}"), BarColumn(), TaskProgressColumn(),
                  TimeRemainingColumn(), console=console) as progresso:
        tarefa = progresso.add_task("Processando", total=None)

        def atualizar(lidos, total):
            progresso.update(tarefa, completed=lidos, total=total or None)

        salvou = _treinar(str(video), exercicio, False, _meta_das_respostas(respostas),
                          arquivo_saida=saida, ao_progresso=atualizar, com_som=com_som)

    console.print(f"\nVideo gerado{' (com som)' if com_som else ''}: [bold]{saida}[/bold]")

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
