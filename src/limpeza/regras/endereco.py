"""Regras de limpeza de CEP, UF e cidade."""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from unidecode import unidecode

from .. import config
from . import CORRIGIDO, INVALIDO, OK, VAZIO, texto
from .documento import somente_digitos
from .nome import titulo_nome

UFS = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia",
    "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
    "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
    "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí",
    "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul",
    "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}
NOME_PARA_UF = {unidecode(n).lower(): sigla for sigla, n in UFS.items()}


def limpar_cep(valor: Any) -> tuple[str, str, str]:
    """8 dígitos (completa os zeros que o Excel comeu) no formato 00000-000."""
    original = texto(valor)
    if not original.strip():
        return "", VAZIO, ""
    if re.search(r"[A-Za-z]", original):
        return "", INVALIDO, "contém letras"
    d = somente_digitos(original)
    if not 5 <= len(d) <= 8:
        return "", INVALIDO, f"{len(d)} dígitos (esperado 8)"
    passos = []
    if len(d) < 8:
        d = d.zfill(8)
        passos.append("zeros à esquerda recuperados")
    if set(d) == {"0"}:
        return "", INVALIDO, "CEP zerado"
    novo = f"{d[:5]}-{d[5:]}"
    if novo == original:
        return novo, OK, ""
    return novo, CORRIGIDO, "; ".join(passos) or "formatado como 00000-000"


def limpar_uf(valor: Any) -> tuple[str, str, str]:
    """Sigla maiúscula válida; converte o nome por extenso ('São Paulo' -> 'SP')."""
    original = texto(valor)
    if not original.strip():
        return "", VAZIO, ""
    s = original.strip()
    if s.upper() in UFS:
        novo = s.upper()
        return (novo, OK, "") if novo == original else (novo, CORRIGIDO, "sigla em maiúsculas")
    chave = " ".join(unidecode(s).lower().split())
    if chave in NOME_PARA_UF:
        return NOME_PARA_UF[chave], CORRIGIDO, f"nome por extenso convertido em sigla ({s})"
    return "", INVALIDO, "UF inexistente"


def limpar_cidade(valor: Any) -> tuple[str, str, str]:
    """Title Case, acento solto (decomposto) recomposto e grafia oficial pela lista de municípios."""
    original = texto(valor)
    if not original.strip():
        return "", VAZIO, ""
    s = unicodedata.normalize("NFC", original)
    s = " ".join(re.sub(r"[^\w\s'\-]|[\d_]", "", s).split())
    novo = titulo_nome(s)
    oficial = config.municipios().get(unidecode(novo).lower())
    passos = []
    if unicodedata.normalize("NFC", original) != original:
        passos.append("acento recomposto")
    if oficial and oficial[0] != novo:
        passos.append("grafia oficial (acentos)")
        novo = oficial[0]
    if novo == original:
        return novo, OK, ""
    if not passos:
        passos.append("caixa ajustada (Title Case)")
    return novo, CORRIGIDO, "; ".join(passos)


def uf_da_cidade(cidade: str) -> str:
    """UF de um município da lista oficial, ou '' se desconhecido."""
    achado = config.municipios().get(unidecode(cidade).lower())
    return achado[1] if achado else ""
