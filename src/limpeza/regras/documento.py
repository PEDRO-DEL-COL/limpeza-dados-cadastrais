"""CPF e CNPJ: limpeza e validação pelos dígitos verificadores (sem biblioteca externa)."""
from __future__ import annotations

import re
from typing import Any

from . import CORRIGIDO, INVALIDO, OK, VAZIO, texto


def somente_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor)


def _dv(digitos: str, pesos: list[int]) -> int:
    resto = sum(int(d) * p for d, p in zip(digitos, pesos)) % 11
    return 0 if resto < 2 else 11 - resto


def cpf_valido(cpf: str) -> bool:
    """CPF só com dígitos (11). Falso para sequências repetidas (111.111.111-11)."""
    if len(cpf) != 11 or not cpf.isdigit() or len(set(cpf)) == 1:
        return False
    d1 = _dv(cpf[:9], list(range(10, 1, -1)))
    d2 = _dv(cpf[:10], list(range(11, 1, -1)))
    return cpf[9:] == f"{d1}{d2}"


def cnpj_valido(cnpj: str) -> bool:
    """CNPJ só com dígitos (14). Falso para sequências repetidas."""
    if len(cnpj) != 14 or not cnpj.isdigit() or len(set(cnpj)) == 1:
        return False
    d1 = _dv(cnpj[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = _dv(cnpj[:13], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return cnpj[12:] == f"{d1}{d2}"


def formatar_cpf(d: str) -> str:
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"


def formatar_cnpj(d: str) -> str:
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def limpar_documento(valor: Any) -> tuple[str, str, str]:
    """Limpa e valida CPF (até 11 dígitos, completa zeros) ou CNPJ (12 a 14 dígitos).

    Documento inválido devolve valor vazio: o sistema novo rejeitaria a importação.
    """
    original = texto(valor)
    if not original.strip():
        return "", VAZIO, ""
    d = somente_digitos(original)
    if not d:
        return "", INVALIDO, "sem dígitos"
    if len(d) > 14:
        return "", INVALIDO, f"{len(d)} dígitos (máximo 14)"

    extras = []
    if len(d) <= 11:
        if len(d) < 11:
            extras.append("zeros à esquerda recuperados")
            d = d.zfill(11)
        if len(set(d)) == 1:
            return "", INVALIDO, "sequência repetida"
        if not cpf_valido(d):
            return "", INVALIDO, "dígito verificador inválido (CPF)"
        novo = formatar_cpf(d)
    else:
        if len(d) < 14:
            extras.append("zeros à esquerda recuperados")
            d = d.zfill(14)
        if len(set(d)) == 1:
            return "", INVALIDO, "sequência repetida"
        if not cnpj_valido(d):
            return "", INVALIDO, "dígito verificador inválido (CNPJ)"
        novo = formatar_cnpj(d)

    if novo == original:
        return novo, OK, ""
    if not extras:
        extras.append("só dígitos" if re.fullmatch(r"\d+", original.strip()) else "formatado")
        extras[0] = "formatado como 000.000.000-00" if len(d) == 11 else "formatado como CNPJ"
    return novo, CORRIGIDO, "; ".join(extras)
