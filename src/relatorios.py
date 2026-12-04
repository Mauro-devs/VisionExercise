from rich import box
from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

LARGURA_BARRA = 30


def _cor_consistencia(consistencia):
    if consistencia is None:
        return "dim"
    if consistencia >= 80:
        return "green"
    if consistencia >= 60:
        return "yellow"
    return "red"


def _formatar_consistencia(consistencia):
    if consistencia is None:
        return Text("--", style="dim")
    return Text(f"{consistencia:.0f}%", style=_cor_consistencia(consistencia))


def _formatar_segundos(valor):
    return f"{valor:.1f}s" if valor is not None else "--"


def grafico_intervalos(intervalos_s):
    """Uma barra por intervalo; a cor mostra o quanto ele fugiu da media (verde = ritmo regular)."""

    if not intervalos_s:
        return Text("Sao necessarias pelo menos 2 repeticoes para medir um intervalo.", style="dim")

    media = sum(intervalos_s) / len(intervalos_s)
    maximo = max(intervalos_s)
    linhas = Text()

    for numero, intervalo in enumerate(intervalos_s, start=1):
        desvio = abs(intervalo - media) / media if media else 0
        cor = "green" if desvio <= 0.15 else "yellow" if desvio <= 0.30 else "red"
        tamanho = max(1, round(intervalo / maximo * LARGURA_BARRA))

        linhas.append(f"rep {numero:>2}->{numero + 1:<2} ", style="dim")
        linhas.append("█" * tamanho, style=cor)
        linhas.append(f" {intervalo:.1f}s\n")

    linhas.append(f"media {media:.1f}s", style="bold")
    linhas.append("   verde: ate 15% da media | amarelo: ate 30% | vermelho: acima", style="dim")
    return linhas


def painel_resumo(resultado, recorde_anterior=None):
    """Resumo de um treino encerrado: numeros, meta e grafico de intervalos."""

    tabela = Table.grid(padding=(0, 2))
    tabela.add_column(style="bold")
    tabela.add_column()

    tabela.add_row("Exercicio", resultado.exercicio)
    tabela.add_row("Modo", resultado.modo)
    tabela.add_row("Repeticoes", str(resultado.repeticoes))
    tabela.add_row("Duracao", f"{resultado.duracao_s:.0f}s")
    tabela.add_row("Intervalo medio", _formatar_segundos(resultado.intervalo_medio_s))
    tabela.add_row("Consistencia", _formatar_consistencia(resultado.consistencia))

    if recorde_anterior is not None and resultado.consistencia is not None:
        if resultado.consistencia > recorde_anterior:
            tabela.add_row("Recorde", Text(f"Novo recorde! (anterior: {recorde_anterior:.0f}%)", style="bold green"))
        else:
            tabela.add_row("Recorde", f"{recorde_anterior:.0f}%")

    if resultado.meta:
        meta = resultado.meta
        status = Text("ATINGIDA", style="bold green") if resultado.meta_atingida else Text("nao atingida", style="bold red")
        tabela.add_row("Meta", f"{meta.repeticoes} repeticoes com {meta.consistencia}% de consistencia")
        tabela.add_row("", status)

    return Panel(Group(tabela, Text(), grafico_intervalos(resultado.intervalos_s)),
                 title="Resumo do treino", border_style="cyan")


def tabela_historico(treinos):
    """Lista de treinos (mais recentes primeiro)."""

    tabela = Table(title="Historico de treinos", box=box.SIMPLE_HEAD)
    for coluna in ("Data", "Exercicio", "Modo", "Reps", "Intervalo medio", "Consistencia", "Meta"):
        tabela.add_column(coluna)

    for treino in treinos:
        if treino.modo != "meta":
            meta = "-"
        else:
            meta = Text("atingida" if treino.meta_atingida else "nao atingida",
                        style="green" if treino.meta_atingida else "red")

        tabela.add_row(treino.data.strftime("%d/%m/%Y %H:%M"), treino.exercicio, treino.modo,
                       str(treino.repeticoes), _formatar_segundos(treino.intervalo_medio_s),
                       _formatar_consistencia(treino.consistencia), meta)

    return tabela


def grafico_evolucao(treinos):
    """Consistencia ao longo do tempo (do mais antigo para o mais recente)."""

    com_dados = [t for t in reversed(treinos) if t.consistencia is not None]

    if not com_dados:
        return Text("Ainda nao ha treinos com consistencia calculada (precisa de ao menos 3 repeticoes).", style="dim")

    linhas = Text("Evolucao da consistencia\n", style="bold")

    for treino in com_dados:
        tamanho = max(1, round(treino.consistencia / 100 * LARGURA_BARRA))
        linhas.append(f"{treino.data.strftime('%d/%m %H:%M')} {treino.exercicio[:10]:<10} ", style="dim")
        linhas.append("█" * tamanho, style=_cor_consistencia(treino.consistencia))
        linhas.append(f" {treino.consistencia:.0f}%\n")

    return linhas
