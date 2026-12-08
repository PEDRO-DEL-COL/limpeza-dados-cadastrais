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


# --------------------------------------------------------------------------- orquestração
@dataclass
class Resultado:
    base: pd.DataFrame            # Base_Limpa
    alteracoes: pd.DataFrame      # Alteracoes
    pendencias: pd.DataFrame      # Pendencias
    resumo: dict                  # números do Resumo
    segundos: float = 0.0


def _montar_pendencias(limpeza: ResultadoLimpeza, dedup) -> pd.DataFrame:
    """Pendências por registro final: só o que a junção/inferência não resolveu."""
    from .registro_alteracoes import COLUNAS_PENDENCIAS
    final = dedup.base.set_index(dedup.base["id"].astype(int))
    linhas = []
    for p in limpeza.problemas:
        alvo = dedup.destino[int(p["id"])]
        valor_final = final.at[alvo, p["campo"]]
        if p["campo"] == "nome":
            if len(str(valor_final).split()) >= 2:
                continue
        elif valor_final not in ("", None) and not (isinstance(valor_final, float) and pd.isna(valor_final)):
            continue
        linhas.append({"id": alvo, "nome": final.at[alvo, "nome"], "motivo": p["motivo"],
                       "campo": p["campo"], "valor_original": p["valor_original"],
                       "detalhe": p["detalhe"] + (f" (registro original id {p['id']})"
                                                  if int(p["id"]) != alvo else "")})
    for r in dedup.revisoes:
        nome_a, nome_b = final.at[r["id_a"], "nome"], final.at[r["id_b"], "nome"]
        detalhe = f"nomes {r['similaridade']:.0f}% parecidos + mesmo {r['chave']}: '{nome_a}' x '{nome_b}'"
        if r.get("motivo"):
            detalhe += f" ({r['motivo']})"
        for lado, outro in ((r["id_a"], r["id_b"]), (r["id_b"], r["id_a"])):
            linhas.append({"id": lado, "nome": final.at[lado, "nome"], "motivo": "Possível duplicata",
                           "campo": "(registro)", "valor_original": f"id {lado} e id {outro}",
                           "detalhe": detalhe})
    df = pd.DataFrame(linhas, columns=COLUNAS_PENDENCIAS)
    return df.assign(_k=df["id"].astype(int)).sort_values(["_k", "motivo"]).drop(columns="_k").reset_index(drop=True)


def _qualidade_depois(base: pd.DataFrame) -> dict[str, int]:
    saida = {}
    for c in CAMPOS:
        col = base[c]
        preenchido = col.map(lambda v: v not in ("", None) and not (isinstance(v, float) and pd.isna(v)))
        if c == "nome":
            preenchido &= col.map(lambda v: len(str(v).split()) >= 2)
        saida[c] = int(preenchido.sum())
    return saida


def processar(bruta: pd.DataFrame, hoje: date | None = None) -> Resultado:
    """Limpeza + deduplicação + pendências + números do resumo."""
    import time
    from .deduplicacao import deduplicar
    inicio = time.perf_counter()
    limpeza = limpar_base(bruta, hoje)
    dedup = deduplicar(limpeza.base, limpeza.registro)
    pendencias = _montar_pendencias(limpeza, dedup)
    alteracoes = limpeza.registro.para_dataframe()

    n_in, n_out = len(bruta), len(dedup.base)
    depois = _qualidade_depois(dedup.base)
    resumo = {
        "total_registros": n_in,
        "registros_base_limpa": n_out,
        "duplicatas_removidas": n_in - n_out,
        "grupos_mesclados": len(dedup.grupos),
        "pendencias": len(pendencias),
        "registros_com_pendencia": int(pendencias["id"].nunique()) if len(pendencias) else 0,
        "alteracoes": len(alteracoes),
        "corrigidos_por_campo": {c: int(alteracoes[alteracoes["campo"] == c].shape[0]) for c in CAMPOS},
        "qualidade_antes_por_campo": {c: 100 * limpeza.ok_por_campo[c] / n_in for c in CAMPOS},
        "qualidade_depois_por_campo": {c: 100 * depois[c] / n_out for c in CAMPOS},
        "qualidade_antes": 100 * sum(limpeza.ok_por_campo.values()) / (n_in * len(CAMPOS)),
        "qualidade_depois": 100 * sum(depois.values()) / (n_out * len(CAMPOS)),
    }
    return Resultado(dedup.base, alteracoes, pendencias, resumo, time.perf_counter() - inicio)
