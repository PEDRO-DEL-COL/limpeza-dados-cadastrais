"""Regenera o material de demonstração do projeto a partir de `dados/entrada`.

Gera:
  - exemplos/clientes_limpos_exemplo.xlsx   (resultado real da limpeza)
  - exemplos/base_limpa_exemplo.csv         (CSV de importação)
  - docs/img/terminal.svg                   (saída real da CLI, usada no README)
  - docs/precisao.md                        (tabela de precisão medida contra o gabarito)
  - docs/antes_depois.md                    (5 linhas originais x limpas, para o README)

Uso:  python scripts/gerar_exemplo.py
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from rich.console import Console

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

import pandas as pd  # noqa: E402

from limpeza.main import _configurar_console, ler_entrada, rodar  # noqa: E402
from limpeza.pipeline import processar  # noqa: E402
from limpeza.precisao import avaliar, carregar_gabarito, tabela_markdown  # noqa: E402

LARGURA_TERMINAL = 100


def _escolher(bruta: pd.DataFrame, limpa: pd.DataFrame, n: int = 5) -> list[int]:
    """Os registros mais bagunçados (vários defeitos ao mesmo tempo), para o antes x depois."""
    def pontos(r) -> int:
        erros_dom = ("gmial", "hotmial", "gnail", ".con", "hotnail", "gmai.")
        return (isinstance(r["cpf"], int) + isinstance(r["data_nascimento"], int)
                + isinstance(r["cep"], int) + str(r["nome"]).isupper()
                + any(e in str(r["email"]).lower() for e in erros_dom)
                + (str(r["telefone"]).startswith(("+55", "0"))) + str(r["email"]).isupper())
    completos = {int(i) for i, r in limpa.iterrows() if r["ids_mesclados"] == ""
                 and all(str(r[c]) not in ("", "nan") for c in ("cpf", "telefone", "email", "cep"))
                 and hasattr(r["data_nascimento"], "year")}
    pontuados = sorted(((pontos(r), int(r["id"])) for _, r in bruta.iterrows() if int(r["id"]) in completos),
                       key=lambda x: (-x[0], x[1]))
    return [i for _, i in pontuados[:n]]


def _antes_depois(entrada: Path) -> str:
    """Tabela Markdown com algumas linhas originais e as mesmas limpas."""
    bruta = ler_entrada(entrada)
    limpa = processar(bruta).base.set_index("id", drop=False)
    escolhidos = _escolher(bruta, limpa)
    linhas = ["| | Nome | CPF | Telefone | E-mail | Nascimento | CEP |", "|---|---|---|---|---|---|---|"]
    for i in escolhidos:
        o = bruta[bruta["id"] == i].iloc[0]
        destino = limpa[limpa["ids_mesclados"].astype(str).str.split(";").map(lambda x: str(i) in x)
                        | (limpa["id"] == i)].iloc[0]
        f = lambda v: str(v).replace("|", "/") if str(v) not in ("nan", "NaT") else ""  # noqa: E731
        nasc = destino["data_nascimento"]
        linhas.append(f"| Antes (id {i}) | {f(o['nome'])} | {f(o['cpf'])} | {f(o['telefone'])} | "
                      f"{f(o['email'])} | {f(o['data_nascimento'])} | {f(o['cep'])} |")
        linhas.append(f"| **Depois** | {f(destino['nome'])} | {f(destino['cpf'])} | {f(destino['telefone'])} | "
                      f"{f(destino['email'])} | {nasc.strftime('%d/%m/%Y') if hasattr(nasc, 'strftime') else ''} | "
                      f"{f(destino['cep'])} |")
    return "\n".join(linhas)


def main() -> int:
    _configurar_console()
    os.chdir(RAIZ)
    entrada = Path("dados/entrada/clientes_baguncados.xlsx")
    if not entrada.exists():
        import gerar_dados
        gerar_dados.gerar(entrada.parent)

    exemplos = Path("exemplos")
    exemplos.mkdir(exist_ok=True)
    svg = Path("docs/img/terminal.svg")
    svg.parent.mkdir(parents=True, exist_ok=True)

    console = Console(record=True, width=LARGURA_TERMINAL, force_terminal=True, color_system="truecolor")
    codigo = rodar(entrada, Path("dados/saida"), console=console)
    if codigo:
        return codigo
    shutil.copy("dados/saida/clientes_limpos.xlsx", exemplos / "clientes_limpos_exemplo.xlsx")
    shutil.copy("dados/saida/base_limpa.csv", exemplos / "base_limpa_exemplo.csv")
    console.save_svg(str(svg), title="Limpeza de Dados Cadastrais")

    resultado = processar(ler_entrada(entrada))
    metricas = avaliar(resultado.base, resultado.pendencias, carregar_gabarito("dados/entrada/_gabarito.xlsx"))
    Path("docs/precisao.md").write_text(tabela_markdown(metricas) + "\n", encoding="utf-8")
    Path("docs/antes_depois.md").write_text(_antes_depois(entrada) + "\n", encoding="utf-8")
    print(f"Gerados: exemplos/, {svg}, docs/precisao.md e docs/antes_depois.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
