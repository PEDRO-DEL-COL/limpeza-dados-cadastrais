"""Regras de limpeza do e-mail."""
from __future__ import annotations

import re
from typing import Any

from rapidfuzz.distance import DamerauLevenshtein

from . import CORRIGIDO, INVALIDO, OK, VAZIO, texto

DOMINIOS_CONHECIDOS = [
    "gmail.com", "hotmail.com", "outlook.com", "yahoo.com.br", "yahoo.com", "uol.com.br",
    "bol.com.br", "icloud.com", "terra.com.br", "live.com", "msn.com", "globo.com",
]
CORRECOES_TLD = {".con": ".com", ".cm": ".com", ".vom": ".com", ".comm": ".com",
                 ".com.bt": ".com.br", ".con.br": ".com.br", ".com.b": ".com.br"}
PADRAO = re.compile(r"^[a-z0-9][a-z0-9._%+\-]*@[a-z0-9\-]+(\.[a-z0-9\-]+)+$")


def corrigir_dominio(dominio: str) -> str:
    """'gmial.com' -> 'gmail.com'; '.con' -> '.com'. Domínio desconhecido fica como está."""
    if dominio in DOMINIOS_CONHECIDOS:
        return dominio
    for errado, certo in CORRECOES_TLD.items():
        if dominio.endswith(errado):
            dominio = dominio[: -len(errado)] + certo
            break
    if dominio in DOMINIOS_CONHECIDOS:
        return dominio
    for conhecido in DOMINIOS_CONHECIDOS:
        if DamerauLevenshtein.distance(dominio, conhecido) <= 1:
            return conhecido
    return dominio


def limpar_email(valor: Any) -> tuple[str, str, str]:
    """Minúsculas, sem espaços nas pontas, formato válido e domínio corrigido (registrando a correção)."""
    original = texto(valor)
    if not original.strip():
        return "", VAZIO, ""
    s = original.strip().lower()
    if s.count("@") != 1 or re.search(r"\s", s):
        return "", INVALIDO, "formato inválido"
    usuario, dominio = s.split("@")
    novo_dominio = corrigir_dominio(dominio)
    novo = f"{usuario}@{novo_dominio}"
    if not PADRAO.match(novo):
        return "", INVALIDO, "formato inválido"
    if novo == original:
        return novo, OK, ""
    passos = []
    if original != original.strip():
        passos.append("espaços removidos")
    if original.strip() != s:
        passos.append("minúsculas")
    if novo_dominio != dominio:
        passos.append(f"domínio corrigido ({dominio} -> {novo_dominio})")
    return novo, CORRIGIDO, "; ".join(passos) or "padronizado"
