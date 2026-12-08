"""Mede a precisão da limpeza e da deduplicação contra o gabarito do gerador."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date

import pandas as pd

CAMPOS_PRECISAO = {
    "cpf": "CPF", "telefone": "Telefone", "email": "E-mail", "data_nascimento": "Data de nascimento",
    "cep": "CEP", "cidade": "Cidade", "uf": "UF", "nome": "Nome",
}
REJEICOES = [
    ("cpf_invalido", "cpf", "CPF inválido vai para Pendências"),
    ("telefone_invalido", "telefone", "Telefone inválido vai para Pendências"),
    ("email_invalido", "email", "E-mail inválido vai para Pendências"),
    ("data_invalida", "data_nascimento", "Data inválida vai para Pendências"),
    ("cep_invalido", "cep", "CEP inválido vai para Pendências"),
    ("nome_suspeito", "nome", "Nome de uma palavra vai para Pendências"),
]


def _txt(v) -> str:
    if v is None or (not isinstance(v, (str, date)) and pd.isna(v)):
        return ""
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d")
    return str(v)


def carregar_gabarito(caminho) -> dict[str, pd.DataFrame]:
    g = pd.read_excel(caminho, sheet_name=None, dtype=str, keep_default_na=False)
    g["Registros"]["id"] = g["Registros"]["id"].astype(int)
    g["Registros"]["pessoa_id"] = g["Registros"]["pessoa_id"].astype(int)
    g["Pessoas"]["pessoa_id"] = g["Pessoas"]["pessoa_id"].astype(int)
    return g


def _pares_em_pendencias(pend: pd.DataFrame) -> set[frozenset]:
    if not len(pend):
        return set()
    alvo = pend[pend["motivo"] == "Possível duplicata"]
    return {frozenset(int(x) for x in re.findall(r"\d+", str(v))) for v in alvo["valor_original"]}


def avaliar(base: pd.DataFrame, pendencias: pd.DataFrame, gabarito: dict[str, pd.DataFrame]) -> dict:
    """Devolve `linhas` (acerto por campo), `rejeicoes` (inválidos -> Pendências) e `dedup`."""
    regs = gabarito["Registros"].set_index("id")
    pessoas = gabarito["Pessoas"].set_index("pessoa_id")
    final = base.copy()
    final["id"] = final["id"].astype(int)
    final = final.set_index("id", drop=False)

    ids_do_grupo: dict[int, list[int]] = {}
    grupo_de: dict[int, int] = {}
    for id_, ids in final["ids_mesclados"].fillna("").items():
        todos = [int(x) for x in str(ids).split(";") if x] or [id_]
        ids_do_grupo[id_] = todos
        for x in todos:
            grupo_de[x] = id_

    ids_por_pessoa = regs.groupby("pessoa_id").apply(lambda d: sorted(d.index), include_groups=False)

    # --- deduplicação -----------------------------------------------------------------
    reais = {"cpf": 0, "provavel": 0, "revisao": 0}
    achados = {"cpf": 0, "provavel": 0, "revisao": 0}
    pares_pend = _pares_em_pendencias(pendencias)
    revisoes_em_pend = 0
    for pid, ids in ids_por_pessoa.items():
        tipo = pessoas.at[pid, "tipo_duplicata"]
        if tipo and len(ids) == 2:
            reais[tipo] += 1
            if grupo_de[ids[0]] == grupo_de[ids[1]]:
                achados[tipo] += 1
            elif tipo == "revisao" and frozenset((grupo_de[ids[0]], grupo_de[ids[1]])) in pares_pend:
                revisoes_em_pend += 1
    mesclados = [g for g, ids in ids_do_grupo.items() if len(ids) > 1]
    errados = [g for g in mesclados if len({regs.at[i, "pessoa_id"] for i in ids_do_grupo[g]}) > 1]

    # --- acerto por campo -----------------------------------------------------------------
    def esperado(grupo: int, campo: str):
        ids = ids_do_grupo[grupo]
        pids = {int(regs.at[i, "pessoa_id"]) for i in ids}
        if len(pids) > 1:
            return None                                   # grupo errado: já conta como falso positivo
        pid = pids.pop()
        if len(ids) > 1 and sorted(ids) == ids_por_pessoa[pid]:
            return pessoas.at[pid, campo]                 # junção correta: vale o dado da pessoa
        if campo == "nome" and regs.at[ids[0], "tipo_duplicata"]:
            return None                                   # variante de nome sem junção: não comparável
        return regs.at[ids[0], campo]

    linhas = []
    for campo, rotulo in CAMPOS_PRECISAO.items():
        total = certos = 0
        for g in final.index:
            e = esperado(g, campo)
            if not e:
                continue
            total += 1
            certos += _txt(final.at[g, campo]) == e
        linhas.append({"regra": rotulo, "avaliados": total, "acertos": certos,
                       "percentual": 100 * certos / total if total else 100.0})

    # --- rejeições corretas ----------------------------------------------------------------
    rejeicoes = []
    for flag, campo, rotulo in REJEICOES:
        ids = [int(i) for i in regs.index[regs[flag] == "True"]]
        em_pend = (set(pendencias.loc[pendencias["campo"] == campo, "id"].astype(int))
                   if len(pendencias) else set())
        certos = sum(1 for i in ids if grupo_de[i] in em_pend
                     and (campo == "nome" or _txt(final.at[grupo_de[i], campo]) == ""))
        rejeicoes.append({"regra": rotulo, "avaliados": len(ids), "acertos": certos,
                          "percentual": 100 * certos / len(ids) if len(ids) else 100.0})

    total = reais["cpf"] + reais["provavel"]
    encontradas = achados["cpf"] + achados["provavel"]
    pct = lambda a, b: 100 * a / b if b else 100.0  # noqa: E731
    return {
        "linhas": linhas, "rejeicoes": rejeicoes,
        "dedup": {
            "duplicatas_gabarito": total, "duplicatas_encontradas": encontradas,
            "recall": pct(encontradas, total),
            "por_cpf": (achados["cpf"], reais["cpf"]),
            "provaveis": (achados["provavel"], reais["provavel"]),
            "grupos_mesclados": len(mesclados), "falsos_positivos": len(errados),
            "falsos_positivos_pct": pct(len(errados), len(mesclados)),
            "precisao": pct(len(mesclados) - len(errados), len(mesclados)),
            "revisoes_gabarito": reais["revisao"], "revisoes_em_pendencias": revisoes_em_pend,
            "revisoes_mescladas_indevidamente": achados["revisao"],
        },
    }


def tabela_markdown(m: dict) -> str:
    """Tabela de precisão em Markdown, usada no README."""
    br = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731
    pc = lambda x: (f"{x:.0f}" if x == 100 else f"{x:.2f}").replace(".", ",") + "%"  # noqa: E731
    d = m["dedup"]
    linhas = ["| Regra | Casos | Acertos | Precisão |", "|---|---:|---:|---:|"]
    for r in [*m["linhas"], *m["rejeicoes"]]:
        linhas.append(f"| {r['regra']} | {br(r['avaliados'])} | {br(r['acertos'])} | {pc(r['percentual'])} |")
    linhas.append(f"| Duplicatas encontradas (recall) | {br(d['duplicatas_gabarito'])} | "
                  f"{br(d['duplicatas_encontradas'])} | {pc(d['recall'])} |")
    linhas.append(f"| Mesclagens corretas (precisão) | {br(d['grupos_mesclados'])} | "
                  f"{br(d['grupos_mesclados'] - d['falsos_positivos'])} | "
                  f"{pc(d['precisao'])} |")
    linhas.append(f"| Quase duplicatas mandadas para revisão | {br(d['revisoes_gabarito'])} | "
                  f"{br(d['revisoes_em_pendencias'])} | "
                  f"{pc(100 * d['revisoes_em_pendencias'] / max(d['revisoes_gabarito'], 1))} |")
    return "\n".join(linhas)
