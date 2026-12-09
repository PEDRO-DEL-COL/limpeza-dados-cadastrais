"""Escrita do Excel de saída (Base_Limpa, Pendencias, Alteracoes, Resumo) e do CSV de importação."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.layout import Layout as LayoutGrafico, ManualLayout
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.worksheet import Worksheet

from .pipeline import CAMPOS, Resultado

FMT_DATA = "DD/MM/YYYY"
LARGURA_MAX = 60
COR_PRINCIPAL = "1F4E79"
COR_SECUNDARIA = "A6A6A6"
FOLGA_FILTRO = 5      # espaço extra no cabeçalho para a seta do filtro não cortar o texto
ROTULOS_CAMPO = {
    "nome": "Nome", "cpf": "CPF", "telefone": "Telefone", "email": "E-mail",
    "data_nascimento": "Data de nascimento", "cep": "CEP", "cidade": "Cidade", "uf": "UF",
}
COLUNAS_BASE_LIMPA = ["id", "nome", "cpf", "telefone", "email", "data_nascimento", "cep", "cidade",
                      "uf", "origem", "ids_mesclados"]


def _limpar(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if hasattr(v, "item") and not isinstance(v, str):
        v = v.item()
    if isinstance(v, str):
        return ILLEGAL_CHARACTERS_RE.sub("", v)
    return v


def _escrever_aba(wb: Workbook, nome: str, tabela: str, df: pd.DataFrame,
                  formatos: dict[str, str] | None = None) -> Worksheet:
    """Escreve `df` como Tabela do Excel, com cabeçalho congelado e colunas dimensionadas."""
    formatos = formatos or {}
    ws = wb.create_sheet(nome)
    cabecalhos = [str(c) for c in df.columns]
    ws.append(cabecalhos)
    larguras = [len(c) for c in cabecalhos]
    for i, r in enumerate(df.itertuples(index=False, name=None), start=2):
        valores = [_limpar(v) for v in r]
        ws.append(valores)
        for j, v in enumerate(valores):
            if isinstance(v, str):
                if v.startswith("="):   # texto do cliente nunca vira fórmula
                    ws.cell(i, j + 1).data_type = "s"
                if len(v) > larguras[j] and i < 400:
                    larguras[j] = len(v)
            elif v is not None and cabecalhos[j] in formatos:
                ws.cell(i, j + 1).number_format = formatos[cabecalhos[j]]
                larguras[j] = max(larguras[j], 10)
    fim = len(df) + 1
    if len(df):
        t = Table(displayName=tabela, ref=f"A1:{get_column_letter(len(cabecalhos))}{fim}")
        t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        ws.add_table(t)
    else:
        for c in ws[1]:
            c.font = Font(bold=True)
    for j, w in enumerate(larguras, start=1):
        ws.column_dimensions[get_column_letter(j)].width = min(w + FOLGA_FILTRO, LARGURA_MAX)
    ws.freeze_panes = "A2"
    return ws


def _tabela_resumo(resultado: Resultado) -> tuple[pd.DataFrame, pd.DataFrame]:
    r = resultado.resumo
    indicadores = pd.DataFrame([
        ("Registros na entrada", r["total_registros"]),
        ("Registros na Base_Limpa", r["registros_base_limpa"]),
        ("Duplicatas removidas", r["duplicatas_removidas"]),
        ("Pendências para revisão humana", r["pendencias"]),
        ("Registros com pendência", r["registros_com_pendencia"]),
        ("Alterações registradas (log)", r["alteracoes"]),
        ("Qualidade antes (% de células corretas)", round(r["qualidade_antes"] / 100, 4)),
        ("Qualidade depois (% de células corretas)", round(r["qualidade_depois"] / 100, 4)),
    ], columns=["Indicador", "Valor"])
    por_campo = pd.DataFrame({
        "Campo": [ROTULOS_CAMPO[c] for c in CAMPOS],
        "Alterações": [r["corrigidos_por_campo"][c] for c in CAMPOS],
        "Qualidade antes": [round(r["qualidade_antes_por_campo"][c] / 100, 4) for c in CAMPOS],
        "Qualidade depois": [round(r["qualidade_depois_por_campo"][c] / 100, 4) for c in CAMPOS],
    })
    return indicadores, por_campo


def _aba_resumo(wb: Workbook, resultado: Resultado) -> None:
    indicadores, por_campo = _tabela_resumo(resultado)
    ws = wb.create_sheet("Resumo")
    ws["A1"] = "Resumo da limpeza"
    ws["A1"].font = Font(bold=True, size=14)

    def tabela(df, topo, nome, formatos):
        for j, c in enumerate(df.columns, start=1):
            ws.cell(topo, j, c)
        for i, linha in enumerate(df.itertuples(index=False, name=None), start=topo + 1):
            for j, v in enumerate(linha, start=1):
                cel = ws.cell(i, j, _limpar(v))
                if df.columns[j - 1] in formatos:
                    cel.number_format = formatos[df.columns[j - 1]]
        fim = topo + len(df)
        t = Table(displayName=nome, ref=f"A{topo}:{get_column_letter(len(df.columns))}{fim}")
        t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        ws.add_table(t)
        return fim

    fim1 = tabela(indicadores, 3, "tbIndicadores", {})
    for i in (fim1 - 1, fim1):               # as duas últimas linhas são percentuais
        ws.cell(i, 2).number_format = "0.0%"
    for i in range(4, fim1 - 1):
        ws.cell(i, 2).number_format = "#,##0"
    topo2 = fim1 + 3
    fim2 = tabela(por_campo, topo2, "tbPorCampo", {
        "Alterações": "#,##0", "Qualidade antes": "0.0%", "Qualidade depois": "0.0%"})
    ws.column_dimensions["A"].width = 42
    for col in "BCD":
        ws.column_dimensions[col].width = 18

    cats = Reference(ws, min_col=1, min_row=topo2 + 1, max_row=fim2)

    g1 = BarChart()
    g1.type = "bar"
    g1.title = "Alterações por campo"
    g1.add_data(Reference(ws, min_col=2, min_row=topo2, max_row=fim2), titles_from_data=True)
    g1.set_categories(cats)
    g1.series[0].graphicalProperties.solidFill = COR_PRINCIPAL
    g1.series[0].graphicalProperties.line.solidFill = COR_PRINCIPAL
    g1.legend = None
    g1.y_axis.number_format = "#,##0"
    _rotulos(g1.series[0], "#,##0")
    _estilizar(g1, 0.17, 0.78, 0.14, 0.76)

    g2 = BarChart()
    g2.type = "bar"
    g2.title = "Qualidade por campo: antes x depois"
    g2.add_data(Reference(ws, min_col=3, max_col=4, min_row=topo2, max_row=fim2), titles_from_data=True)
    g2.set_categories(cats)
    for s_, cor in zip(g2.series, (COR_SECUNDARIA, COR_PRINCIPAL)):
        s_.graphicalProperties.solidFill = cor
        s_.graphicalProperties.line.solidFill = cor
        _rotulos(s_, "0%")
    g2.y_axis.number_format = "0%"
    g2.y_axis.scaling.min, g2.y_axis.scaling.max = 0, 1.1
    g2.y_axis.majorUnit = 0.2
    g2.legend.position = "t"
    g2.legend.overlay = False
    g2.legend.txPr = _texto(900, "595959")
    _estilizar(g2, 0.17, 0.78, 0.2, 0.7)
    g2.height = 10.5
    ws.add_chart(g1, "F3")
    ws.add_chart(g2, "F21")


def _texto(tamanho: int, cor: str) -> RichText:
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=CharacterProperties(sz=tamanho, solidFill=cor)),
                                 endParaRPr=CharacterProperties(sz=tamanho))])


def _rotulos(serie, formato: str) -> None:
    serie.dLbls = DataLabelList()
    serie.dLbls.showVal = True
    for atr in ("showSerName", "showCatName", "showLegendKey", "showPercent"):
        setattr(serie.dLbls, atr, False)
    serie.dLbls.numFmt = formato
    serie.dLbls.position = "outEnd"
    serie.dLbls.txPr = _texto(900, "404040")


def _estilizar(g: BarChart, x: float, w: float, y: float, h: float) -> None:
    """Padrão visual: eixos visíveis, grade horizontal clara, título/legenda sem sobrepor."""
    g.title.overlay = False
    g.title.tx.rich.p[0].pPr = ParagraphProperties(defRPr=CharacterProperties(sz=1200, b=True, solidFill="404040"))
    for run in g.title.tx.rich.p[0].r:
        run.rPr = CharacterProperties(sz=1200, b=True, solidFill="404040")
    g.x_axis.delete = False
    g.y_axis.delete = False
    g.x_axis.scaling.orientation = "maxMin"        # primeiro campo no topo
    g.x_axis.majorGridlines = None
    g.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E7E6E6", w=6350))
    g.x_axis.spPr = GraphicalProperties(ln=LineProperties(solidFill="BFBFBF", w=9525))
    g.y_axis.spPr = GraphicalProperties(ln=LineProperties(noFill=True))
    g.x_axis.txPr = _texto(900, "595959")
    g.y_axis.txPr = _texto(900, "595959")
    g.x_axis.majorTickMark = g.y_axis.majorTickMark = "none"
    g.gapWidth = 60
    g.height, g.width = 8.5, 16
    g.plot_area.layout = LayoutGrafico(manualLayout=ManualLayout(
        layoutTarget="inner", xMode="edge", yMode="edge", x=x, y=y, w=w - 0.12, h=h))


def escrever_excel(resultado: Resultado, caminho: Path) -> Path:
    """Gera o Excel com as abas Base_Limpa, Pendencias, Alteracoes e Resumo."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)
    _escrever_aba(wb, "Base_Limpa", "tbBaseLimpa", resultado.base[COLUNAS_BASE_LIMPA],
                  {"data_nascimento": FMT_DATA})
    ws = _escrever_aba(wb, "Pendencias", "tbPendencias", resultado.pendencias)
    for linha in ws.iter_rows(min_row=2, min_col=6, max_col=6):
        linha[0].alignment = Alignment(wrap_text=True, vertical="top")
    _escrever_aba(wb, "Alteracoes", "tbAlteracoes", resultado.alteracoes)
    _aba_resumo(wb, resultado)
    wb.save(caminho)
    return caminho


def escrever_csv(resultado: Resultado, caminho: Path) -> Path:
    """Base_Limpa em CSV UTF-8 com `;` (datas dd/mm/aaaa), pronto para importar."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = resultado.base[COLUNAS_BASE_LIMPA].copy()
    saida["data_nascimento"] = saida["data_nascimento"].map(
        lambda d: d.strftime("%d/%m/%Y") if hasattr(d, "strftime") else "")
    saida.to_csv(caminho, sep=";", index=False, encoding="utf-8-sig")
    return caminho
