"""Regras de limpeza do nome."""
from __future__ import annotations

import re
from typing import Any

from . import CORRIGIDO, OK, SUSPEITO, VAZIO, texto

PARTICULAS = {"da", "de", "do", "das", "dos", "e"}
ROMANOS = {"ii", "iii", "iv"}


def _capitalizar(parte: str) -> str:
    return parte[:1].upper() + parte[1:].lower()


def titulo_nome(nome: str) -> str:
    """Title Case com exceções: 'maria DA silva' -> 'Maria da Silva'; "joão d'ávila" -> "João D'Ávila"."""
    saida = []
    for i, palavra in enumerate(nome.split(" ")):
        baixa = palavra.lower()
        if i > 0 and baixa in PARTICULAS:
            saida.append(baixa)
        elif baixa in ROMANOS:
            saida.append(baixa.upper())
        else:
            saida.append("-".join("'".join(_capitalizar(p) for p in h.split("'"))
                                  for h in palavra.split("-")))
    return " ".join(saida)


def limpar_nome(valor: Any) -> tuple[str, str, str]:
    """Trim, espaços duplos, Title Case, remove números/símbolos; 1 palavra só = suspeito."""
    original = texto(valor)
    if not original.strip():
        return "", VAZIO, ""
    s = original.replace("’", "'").replace("`", "'").replace("´", "'")
    s = re.sub(r"\([^)]*\)", "", s)  # anotações como "(cliente)"
    sem_simbolos = re.sub(r"[^\w\s'.\-]|[\d_]", "", s)
    # ponto só vale depois de letra (abreviação "Ma."); hífen/apóstrofo soltos são ruído
    sem_simbolos = re.sub(r"(?<![^\W\d_])\.", "", sem_simbolos)
    sem_simbolos = re.sub(r"(?<![^\W\d_])['\-]|['\-](?![^\W\d_])", "", sem_simbolos)
    compacto = " ".join(sem_simbolos.split())
    novo = titulo_nome(compacto)

    mudancas = []
    if " ".join(original.split()) != original:
        mudancas.append("espaços extras removidos")
    if sem_simbolos != s:
        mudancas.append("números/símbolos removidos")
    if novo != compacto or (not mudancas and novo != original):
        if novo.lower() == compacto.lower() and compacto not in (compacto.upper(), compacto.lower()):
            mudancas.append("maiúsculas ajustadas")
        else:
            mudancas.append("caixa ajustada (Title Case)")
    if not novo:
        return "", VAZIO, ""
    if len(novo.split()) < 2:
        return novo, SUSPEITO, "nome com uma palavra só" + (
            f" ({'; '.join(mudancas)})" if mudancas else "")
    if novo == original:
        return novo, OK, ""
    return novo, CORRIGIDO, "; ".join(mudancas) or "padronizado"
