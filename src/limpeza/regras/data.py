"""Regras de limpeza da data de nascimento."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from . import CORRIGIDO, INVALIDO, OK, VAZIO, texto

IDADE_MAXIMA = 110
BASE_EXCEL = date(1899, 12, 30)


def formatar_data(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _subtrair_anos(d: date, anos: int) -> date:
    try:
        return d.replace(year=d.year - anos)
    except ValueError:  # 29/02
        return d.replace(year=d.year - anos, day=28)


def _ano_2_digitos(yy: int, hoje: date) -> int:
    return 2000 + yy if yy <= hoje.year % 100 else 1900 + yy


def limpar_data(valor: Any, hoje: date | None = None) -> tuple[date | str, str, str]:
    """Aceita dd/mm/aaaa, dd-mm-aa, aaaa-mm-dd e serial do Excel. Rejeita futura e idade > 110.

    Devolve um `datetime.date` (ou '' quando vazio/inválida).
    """
    hoje = hoje or date.today()
    original = texto(valor)
    if not original.strip():
        return "", VAZIO, ""

    formato = ""
    try:
        if isinstance(valor, datetime):
            d, formato = valor.date(), "data"
        elif isinstance(valor, date):
            d, formato = valor, "data"
        elif isinstance(valor, (int, float)) or re.fullmatch(r"\d{4,6}(\.\d+)?", original.strip()):
            serial = int(float(original))
            if not 1 <= serial <= 73050:
                return "", INVALIDO, "número de série fora do intervalo"
            d, formato = BASE_EXCEL + timedelta(days=serial), "serial do Excel convertido"
        else:
            s = original.strip().split(" ")[0].split("T")[0]
            if m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s):
                a, mes, dia = int(m[1]), int(m[2]), int(m[3])
                formato = "formato aaaa-mm-dd convertido"
            elif m := re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})", s):
                dia, mes, a = int(m[1]), int(m[2]), int(m[3])
                if len(m[3]) == 2:
                    a = _ano_2_digitos(a, hoje)
                    formato = "ano de 2 dígitos expandido"
                else:
                    formato = "formato dd/mm/aaaa"
            else:
                return "", INVALIDO, "formato de data não reconhecido"
            d = date(a, mes, dia)
    except (ValueError, OverflowError):
        return "", INVALIDO, "data inexistente"

    if d > hoje:
        return "", INVALIDO, "data no futuro"
    if d < _subtrair_anos(hoje, IDADE_MAXIMA):
        return "", INVALIDO, f"idade acima de {IDADE_MAXIMA} anos"
    if formato in ("data", "formato dd/mm/aaaa") and (formato == "data" or formatar_data(d) == original.strip()):
        return d, OK, ""
    return d, CORRIGIDO, formato.replace("formato dd/mm/aaaa", "padronizada para dd/mm/aaaa")
