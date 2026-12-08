"""Deduplicação e merge de cadastros.

Regras (falso positivo é pior que falso negativo: na dúvida, NÃO junta e manda para Pendências):
1. Mesmo CPF válido -> mesma pessoa.
2. Sem CPF para comparar: nome normalizado com similaridade >= 90% (rapidfuzz) E mesmo telefone
   OU mesmo e-mail -> mesma pessoa provável.
3. Similaridade entre 80% e 90% (com mesmo telefone/e-mail) -> possível duplicata, vai para revisão.
Travas: CPFs diferentes ou datas de nascimento diferentes nunca são juntados (pai e filho com o
mesmo telefone, homônimos); nomes de uma palavra só nunca são juntados automaticamente.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations

import pandas as pd
from rapidfuzz import fuzz
from unidecode import unidecode

from .registro_alteracoes import RegistroAlteracoes

LIMIAR_AUTOMATICO = 90.0
LIMIAR_REVISAO = 80.0
MAX_GRUPO = 30   # telefone/e-mail compartilhado por mais registros que isso não serve de chave
CAMPOS_DADOS = ["nome", "cpf", "telefone", "email", "data_nascimento", "cep", "cidade", "uf"]
PRIORIDADE_ORIGEM = {"Sistema antigo": 0, "Planilha": 1, "WhatsApp": 2}


def normalizar_nome(nome: str) -> str:
    """Sem acento, minúsculo, só letras e espaços simples: 'JOÃO  D'Ávila' -> 'joao davila'."""
    return " ".join(re.sub(r"[^a-z ]", "", unidecode(str(nome)).lower()).split())


def _vazio(v) -> bool:
    return v is None or v == "" or (isinstance(v, float) and pd.isna(v))


@dataclass
class ResultadoDedup:
    base: pd.DataFrame                              # registros únicos, com `ids_mesclados`
    grupos: dict[int, list[int]]                    # id mantido -> todos os ids do grupo (se > 1)
    revisoes: list[dict] = field(default_factory=list)   # possíveis duplicatas (80 a 90%)
    mesclagens: list[dict] = field(default_factory=list)  # {id, mantido, regra}
    destino: dict[int, int] = field(default_factory=dict)  # id original -> id mantido


class _Grupos:
    """Union-find que recusa juntar quando CPFs ou nascimentos entram em conflito."""

    def __init__(self, df: pd.DataFrame):
        self.pai = {i: i for i in df.index}
        self.cpfs = {i: ({df.at[i, "cpf"]} if not _vazio(df.at[i, "cpf"]) else set()) for i in df.index}
        self.datas = {i: ({df.at[i, "data_nascimento"]} if not _vazio(df.at[i, "data_nascimento"])
                          else set()) for i in df.index}

    def raiz(self, i):
        while self.pai[i] != i:
            self.pai[i] = self.pai[self.pai[i]]
            i = self.pai[i]
        return i

    def conflito(self, a, b) -> str:
        ra, rb = self.raiz(a), self.raiz(b)
        if len(self.cpfs[ra] | self.cpfs[rb]) > 1:
            return "CPFs diferentes"
        if len(self.datas[ra] | self.datas[rb]) > 1:
            return "nascimentos diferentes"
        return ""

    def unir(self, a, b) -> bool:
        ra, rb = self.raiz(a), self.raiz(b)
        if ra == rb:
            return True
        if self.conflito(a, b):
            return False
        self.pai[rb] = ra
        self.cpfs[ra] |= self.cpfs[rb]
        self.datas[ra] |= self.datas[rb]
        return True


def _pares_candidatos(df: pd.DataFrame):
    """Pares de linhas que dividem telefone ou e-mail: {(i, j): 'telefone' | 'e-mail' | 'telefone e e-mail'}."""
    motivos: dict[tuple, set] = defaultdict(set)
    for coluna, rotulo in (("telefone", "telefone"), ("email", "e-mail")):
        grupos = df[df[coluna].astype(str) != ""].groupby(coluna).groups
        for membros in grupos.values():
            if 1 < len(membros) <= MAX_GRUPO:
                for a, b in combinations(sorted(membros), 2):
                    motivos[(a, b)].add(rotulo)
    return {par: " e ".join(sorted(m)) for par, m in motivos.items()}


def _completude(linha: pd.Series) -> int:
    return sum(not _vazio(linha[c]) for c in CAMPOS_DADOS)


def _chave_nome(linha: pd.Series):
    """Melhor nome do grupo: sem abreviação, mais longo, com acentos; depois origem e id."""
    nome = str(linha["nome"])
    abreviados = sum(1 for p in nome.split() if p.endswith("."))
    acentos = sum(1 for c in nome if ord(c) > 127)
    return (abreviados, -len(nome), -acentos, PRIORIDADE_ORIGEM.get(linha["origem"], 9),
            int(linha["id"]))


def deduplicar(base: pd.DataFrame, registro: RegistroAlteracoes | None = None) -> ResultadoDedup:
    """Agrupa duplicatas e faz o merge (registro mais completo + campos vazios preenchidos)."""
    registro = registro if registro is not None else RegistroAlteracoes()
    df = base.reset_index(drop=True).copy()
    df["_nome_norm"] = df["nome"].map(normalizar_nome)
    grupos = _Grupos(df)
    motivo_uniao: dict[int, str] = {}
    revisoes: list[dict] = []

    # 1) mesmo CPF válido
    for _, membros in df[df["cpf"].astype(str) != ""].groupby("cpf").groups.items():
        membros = list(membros)
        for m in membros[1:]:
            if grupos.unir(membros[0], m):
                motivo_uniao[m] = "mesmo CPF"

    # 2) nome parecido + mesmo telefone/e-mail (do mais parecido para o menos)
    candidatos = []
    for (a, b), rotulo in _pares_candidatos(df).items():
        if grupos.raiz(a) == grupos.raiz(b):
            continue
        sim = fuzz.ratio(df.at[a, "_nome_norm"], df.at[b, "_nome_norm"])
        if sim >= LIMIAR_REVISAO:
            candidatos.append((sim, a, b, rotulo))
    for sim, a, b, rotulo in sorted(candidatos, key=lambda x: -x[0]):
        if grupos.raiz(a) == grupos.raiz(b):
            continue
        uma_palavra = len(df.at[a, "_nome_norm"].split()) < 2 or len(df.at[b, "_nome_norm"].split()) < 2
        conflito = grupos.conflito(a, b)
        if sim >= LIMIAR_AUTOMATICO and not uma_palavra and not conflito:
            grupos.unir(a, b)
            motivo_uniao[b] = f"nome {sim:.0f}% parecido + mesmo {rotulo}"
        elif not conflito:
            revisoes.append({"id_a": int(df.at[a, "id"]), "id_b": int(df.at[b, "id"]),
                             "similaridade": round(float(sim), 1), "chave": rotulo,
                             "motivo": "nome de uma palavra só" if uma_palavra else None})

    # merge
    componentes: dict[int, list[int]] = defaultdict(list)
    for i in df.index:
        componentes[grupos.raiz(i)].append(i)

    saida, destino, mesclagens, grupos_ids = [], {}, [], {}
    for membros in componentes.values():
        sub = df.loc[membros]
        ordem = sorted(membros, key=lambda i: (-_completude(df.loc[i]),
                                               PRIORIDADE_ORIGEM.get(df.at[i, "origem"], 9),
                                               int(df.at[i, "id"])))
        mantido = ordem[0]
        registro_final = df.loc[mantido, CAMPOS_DADOS + ["origem", "id"]].to_dict()
        id_mantido = int(registro_final["id"])
        if len(membros) > 1:
            melhor = min((df.loc[i] for i in membros), key=_chave_nome)
            if melhor["nome"] != registro_final["nome"]:
                registro.registrar(id_mantido, "nome", registro_final["nome"], melhor["nome"],
                                   f"deduplicação: nome mais completo do id {int(melhor['id'])}")
                registro_final["nome"] = melhor["nome"]
            for campo in CAMPOS_DADOS:
                if _vazio(registro_final[campo]):
                    for i in ordem[1:]:
                        if not _vazio(df.at[i, campo]):
                            registro_final[campo] = df.at[i, campo]
                            registro.registrar(id_mantido, campo, "", df.at[i, campo],
                                               f"deduplicação: preenchido com dado do id {int(df.at[i, 'id'])}")
                            break
            todos = sorted(int(df.at[i, "id"]) for i in membros)
            grupos_ids[id_mantido] = todos
            for i in membros:
                if i != mantido:
                    outro = int(df.at[i, "id"])
                    regra = motivo_uniao.get(i) or motivo_uniao.get(mantido) or "grupo de duplicatas"
                    mesclagens.append({"id": outro, "mantido": id_mantido, "regra": regra})
                    registro.registrar(outro, "(registro)", f"id {outro}", f"mesclado no id {id_mantido}",
                                       f"deduplicação: {regra}")
            registro_final["ids_mesclados"] = ";".join(map(str, todos))
        else:
            registro_final["ids_mesclados"] = ""
        for i in membros:
            destino[int(df.at[i, "id"])] = id_mantido
        saida.append(registro_final)

    colunas = ["id", *CAMPOS_DADOS, "origem", "ids_mesclados"]
    final = pd.DataFrame(saida, columns=colunas)
    final = final.assign(_k=final["id"].astype(int)).sort_values("_k").drop(columns="_k").reset_index(drop=True)
    # revisões em termos de ids mantidos, sem pares já resolvidos
    rev = []
    for r in revisoes:
        a, b = destino[r["id_a"]], destino[r["id_b"]]
        if a != b:
            rev.append({**r, "id_a": a, "id_b": b})
    return ResultadoDedup(final, grupos_ids, rev, mesclagens, destino)
