"""Interface de linha de comando da Limpeza de Dados Cadastrais."""
from __future__ import annotations

import sys
from contextlib import nullcontext
from pathlib import Path
from typing import Optional

import pandas as pd
import typer
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .pipeline import CAMPOS, COLUNAS_BASE, processar
from .relatorio import ROTULOS_CAMPO, escrever_csv, escrever_excel

app = typer.Typer(add_completion=False,
                  help="Limpa, valida e deduplica uma base de cadastro de clientes.")

NOME_EXCEL = "clientes_limpos.xlsx"
NOME_CSV = "base_limpa.csv"


def _configurar_console() -> None:
    """Força UTF-8 na saída para os acentos aparecerem no console do Windows."""
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError, OSError):
            pass


def _aguarde(console: Console, mensagem: str):
    """Spinner no terminal; desligado quando a saída está sendo gravada (SVG)."""
    return nullcontext() if console.record else console.status(mensagem)


def ler_entrada(caminho: Path) -> pd.DataFrame:
    """Lê .xlsx/.xls/.csv sem converter tipos (CPF numérico, datas seriais etc. chegam como vieram)."""
    if caminho.suffix.lower() == ".csv":
        df = pd.read_csv(caminho, sep=None, engine="python", dtype=object, encoding="utf-8-sig")
    else:
        df = pd.read_excel(caminho, dtype=object)
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "id" not in df.columns:
        df.insert(0, "id", range(1, len(df) + 1))
    for coluna in COLUNAS_BASE:
        if coluna not in df.columns:
            df[coluna] = ""
    df["id"] = df["id"].astype(int)
    return df[COLUNAS_BASE]


def _pct(x: float) -> str:
    return f"{x:.1f}%".replace(".", ",")


def _tabela_campos(r) -> Table:
    t = Table(title="Resultado por campo", box=box.SIMPLE_HEAD)
    t.add_column("Campo")
    t.add_column("Alterações", justify="right")
    t.add_column("Qualidade antes", justify="right")
    t.add_column("Qualidade depois", justify="right")
    for c in CAMPOS:
        t.add_row(ROTULOS_CAMPO[c], f"{r['corrigidos_por_campo'][c]:,}".replace(",", "."),
                  _pct(r["qualidade_antes_por_campo"][c]),
                  f"[green]{_pct(r['qualidade_depois_por_campo'][c])}[/green]")
    return t


def rodar(entrada: Path, saida: Path = Path("dados/saida"), console: Optional[Console] = None,
          erro: Optional[Console] = None) -> int:
    """Executa a limpeza e exibe o resultado em `console`. Devolve o código de saída."""
    console = console or Console()
    erro = erro or Console(stderr=True)
    if not entrada.is_file():
        erro.print(f"[red]Arquivo de entrada não encontrado: {entrada}[/red]")
        return 2
    try:
        bruta = ler_entrada(entrada)
    except Exception as e:  # arquivo corrompido, formato inesperado...
        erro.print(f"[red]Não foi possível ler {entrada}: {e}[/red]")
        return 2

    console.print(Panel.fit("[bold]Limpeza de Dados Cadastrais[/bold]\nClínica Vet Patas & Cia",
                            border_style="cyan"))
    with _aguarde(console, "Limpando, validando e deduplicando..."):
        resultado = processar(bruta)
    r = resultado.resumo
    console.print(_tabela_campos(r))

    saida = Path(saida)
    try:
        with _aguarde(console, "Gravando os arquivos de saída..."):
            xlsx = escrever_excel(resultado, saida / NOME_EXCEL)
            csv = escrever_csv(resultado, saida / NOME_CSV)
    except PermissionError:
        erro.print(f"[red]Não foi possível gravar em {saida}. Feche o arquivo no Excel e rode de novo.[/red]")
        return 1

    linhas = [
        f"Registros lidos: [bold]{r['total_registros']:,}[/bold]".replace(",", "."),
        f"Duplicatas removidas: [bold]{r['duplicatas_removidas']:,}[/bold]  "
        f"-> Base_Limpa com [bold]{r['registros_base_limpa']:,}[/bold] clientes".replace(",", "."),
        f"Alterações registradas: [bold]{r['alteracoes']:,}[/bold]".replace(",", "."),
        f"Pendências para revisão: [yellow]{r['pendencias']:,}[/yellow] "
        f"([yellow]{r['registros_com_pendencia']:,}[/yellow] clientes)".replace(",", "."),
        f"Qualidade dos dados: {_pct(r['qualidade_antes'])} -> [bold green]{_pct(r['qualidade_depois'])}[/bold green]",
        f"Tempo de processamento: {resultado.segundos:.1f}s",
        *[f"Gerado: [cyan]{p.as_posix()}[/cyan]" for p in (xlsx, csv)],
    ]
    console.print(Panel("\n".join(linhas), title="Resumo", border_style="green", expand=False))
    return 0


@app.command()
def executar(
    entrada: Path = typer.Option(..., "--entrada", "-e", help="Planilha de entrada (.xlsx, .xls ou .csv)."),
    saida: Path = typer.Option(Path("dados/saida"), "--saida", "-s",
                               help="Pasta de saída (Excel com 4 abas e CSV de importação)."),
) -> None:
    """Limpa e deduplica o cadastro: gera Base_Limpa, Pendencias, Alteracoes e Resumo."""
    _configurar_console()
    codigo = rodar(entrada, saida)
    if codigo:
        raise typer.Exit(codigo)


def main() -> None:
    """Ponto de entrada: `python -m limpeza`."""
    app()


if __name__ == "__main__":
    main()
