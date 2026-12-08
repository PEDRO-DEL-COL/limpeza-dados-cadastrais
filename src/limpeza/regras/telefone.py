"""Regras de limpeza do telefone brasileiro."""
from __future__ import annotations

from typing import Any

from .. import config
from . import CORRIGIDO, INVALIDO, OK, VAZIO, texto
from .documento import somente_digitos


def formatar_telefone(ddd: str, local: str) -> str:
    """('11', '987654321') -> '(11) 98765-4321'; ('11', '34567890') -> '(11) 3456-7890'."""
    return f"({ddd}) {local[:-4]}-{local[-4:]}"


def tipo_telefone(limpo: str) -> str:
    """'celular' ou 'fixo' para um telefone já formatado/limpo."""
    d = somente_digitos(limpo)
    return "celular" if len(d) == 11 else "fixo"


def limpar_telefone(valor: Any, ddds: frozenset[str] | None = None) -> tuple[str, str, str]:
    """Só dígitos, tira +55 e 0 de operadora, acrescenta o 9 do celular antigo, valida o DDD."""
    original = texto(valor)
    if not original.strip():
        return "", VAZIO, ""
    ddds = ddds if ddds is not None else config.ddds_validos()
    d = somente_digitos(original)
    if not d:
        return "", INVALIDO, "sem dígitos"

    passos = []
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
        passos.append("+55 removido")
    if d.startswith("0") and len(d) in (11, 12):
        d = d[1:]
        passos.append("0 de operadora removido")

    if len(d) in (8, 9):
        return "", INVALIDO, "sem DDD"
    if len(d) not in (10, 11):
        return "", INVALIDO, f"{len(d)} dígitos"
    ddd, local = d[:2], d[2:]
    if ddd not in ddds:
        return "", INVALIDO, f"DDD {ddd} inexistente"

    if len(local) == 9:
        if local[0] != "9":
            return "", INVALIDO, "celular de 9 dígitos que não começa com 9"
    else:
        if local[0] in "6789":                      # celular antigo, de antes do 9º dígito
            local = "9" + local
            passos.append("9º dígito acrescentado")
        elif local[0] not in "2345":
            return "", INVALIDO, "número fixo não começa com 2 a 5"

    novo = formatar_telefone(ddd, local)
    if novo == original:
        return novo, OK, ""
    if not passos:
        passos.append("formatado como (00) 00000-0000")
    return novo, CORRIGIDO, "; ".join(passos)
