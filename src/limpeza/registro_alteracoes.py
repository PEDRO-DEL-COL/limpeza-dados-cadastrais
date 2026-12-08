"""Registro campo a campo das alterações e das pendências para revisão humana."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd

COLUNAS_ALTERACOES = ["id", "campo", "valor_original", "valor_novo", "regra"]
COLUNAS_PENDENCIAS = ["id", "nome", "motivo", "campo", "valor_original", "detalhe"]


def como_texto(valor) -> str:
    """Texto de um valor para o log (datas em dd/mm/aaaa, inteiros sem '.0')."""
    from .regras import texto
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return texto(valor)


@dataclass
class RegistroAlteracoes:
    """Uma linha para cada mudança: (id, campo, valor_original, valor_novo, regra)."""
    linhas: list[tuple] = field(default_factory=list)

    def registrar(self, id_, campo: str, original, novo, regra: str) -> None:
        self.linhas.append((id_, campo, como_texto(original), como_texto(novo), regra))

    def para_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(self.linhas, columns=COLUNAS_ALTERACOES)

    def __len__(self) -> int:
        return len(self.linhas)


@dataclass
class Pendencia:
    id: int
    motivo: str
    campo: str
    valor_original: str
    detalhe: str = ""
