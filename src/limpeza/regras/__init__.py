"""Regras de limpeza, uma por campo.

Toda regra é uma função pura: recebe o valor cru e devolve `(valor_novo, status, mensagem)`.
"""
from __future__ import annotations

import math
from typing import Any

OK = "ok"                # já estava no padrão e válido
CORRIGIDO = "corrigido"  # mudou, e o resultado é válido
INVALIDO = "invalido"    # não tem conserto: valor_novo fica vazio e o caso vai para Pendências
SUSPEITO = "suspeito"    # mantido, mas precisa de revisão humana
VAZIO = "vazio"          # nada informado


def texto(valor: Any) -> str:
    """Valor cru de uma célula como texto (None/NaN viram '', 1234.0 vira '1234')."""
    if valor is None:
        return ""
    if isinstance(valor, float):
        if math.isnan(valor):
            return ""
        if valor.is_integer():
            return str(int(valor))
    try:
        import pandas as pd
        if valor is pd.NaT or (not isinstance(valor, (str, int, float)) and pd.isna(valor)):
            return ""
    except (TypeError, ValueError):
        pass
    return str(valor)
