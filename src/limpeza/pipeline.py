"""Aplica as regras de limpeza na base inteira, registrando cada alteração."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Callable

import pandas as pd

from .regras import CORRIGIDO, INVALIDO, OK, SUSPEITO, VAZIO, texto
from .regras.data import limpar_data
from .regras.documento import limpar_documento
from .regras.email import limpar_email
from .regras.endereco import limpar_cep, limpar_cidade, limpar_uf, uf_da_cidade
from .regras.nome import limpar_nome
from .regras.telefone import limpar_telefone
from .registro_alteracoes import RegistroAlteracoes, como_texto

CAMPOS: dict[str, Callable] = {
    "nome": limpar_nome, "cpf": limpar_documento, "telefone": limpar_telefone,
    "email": limpar_email, "data_nascimento": limpar_data, "cep": limpar_cep,
    "cidade": limpar_cidade, "uf": limpar_uf,
}
COLUNAS_BASE = ["id", *CAMPOS, "origem"]
MOTIVOS = {
    "nome": "Nome suspeito", "cpf": "CPF inválido", "telefone": "Telefone inválido",
    "email": "E-mail inválido", "data_nascimento": "Data de nascimento inválida",
    "cep": "CEP inválido", "cidade": "Cidade inválida", "uf": "UF inválida",
}


@dataclass
class ResultadoLimpeza:
    base: pd.DataFrame                       # base com os campos já limpos (antes da deduplicação)
    registro: RegistroAlteracoes
    problemas: list[dict] = field(default_factory=list)   # {id, campo, motivo, valor_original, detalhe}
    ok_por_campo: dict[str, int] = field(default_factory=dict)   # células já no padrão (qualidade "antes")
    corrigidos_por_campo: dict[str, int] = field(default_factory=dict)


def limpar_base(bruta: pd.DataFrame, hoje: date | None = None) -> ResultadoLimpeza:
    """Limpa campo a campo. `bruta` tem as colunas de `COLUNAS_BASE` (as que faltarem ficam vazias)."""
    hoje = hoje or date.today()
    registro = RegistroAlteracoes()
    problemas: list[dict] = []
    ok = {c: 0 for c in CAMPOS}
    corrigidos = {c: 0 for c in CAMPOS}
    linhas = []

    for linha in bruta.to_dict("records"):
        id_ = linha["id"]
        nova = {"id": id_, "origem": texto(linha.get("origem"))}
        for campo, regra in CAMPOS.items():
            original = linha.get(campo)
            if campo == "data_nascimento":
                novo, status, msg = regra(original, hoje)
            else:
                novo, status, msg = regra(original)
            if status == OK:
                ok[campo] += 1
            elif status in (CORRIGIDO, INVALIDO, SUSPEITO) and como_texto(original) != como_texto(novo):
                registro.registrar(id_, campo, original, novo, f"{campo}: {msg}")
                if status in (CORRIGIDO, SUSPEITO):
                    corrigidos[campo] += 1
            if status in (INVALIDO, SUSPEITO):
                problemas.append({"id": id_, "campo": campo, "motivo": MOTIVOS[campo],
                                  "valor_original": como_texto(original), "detalhe": msg})
            nova[campo] = novo if status != VAZIO else ""
        _inferir_uf(nova, registro)
        linhas.append(nova)

    base = pd.DataFrame(linhas, columns=COLUNAS_BASE)
    return ResultadoLimpeza(base, registro, problemas, ok, corrigidos)


def _inferir_uf(linha: dict, registro: RegistroAlteracoes) -> None:
    """UF vazia ou inválida: se a cidade é conhecida, a UF vem dela."""
    if linha["uf"] or not linha["cidade"]:
        return
    uf = uf_da_cidade(linha["cidade"])
    if uf:
        linha["uf"] = uf
        registro.registrar(linha["id"], "uf", "", uf, "uf: inferida pela cidade")
