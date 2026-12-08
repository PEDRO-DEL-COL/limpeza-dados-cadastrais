"""Ponta a ponta: roda a CLI de verdade (subprocess) e confere o Excel/CSV contra o gabarito.

Critérios da SPEC (seção 7): CPFs recuperados, inválidos em Pendências, deduplicação com
poucos falsos positivos, telefones formatados, log de alterações e tempo < 30 s.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from limpeza.precisao import avaliar, carregar_gabarito

RAIZ = Path(__file__).resolve().parents[1]


def _rodar(entrada: Path, saida: Path):
    return subprocess.run(
        [sys.executable, "-m", "limpeza", "--entrada", str(entrada), "--saida", str(saida)],
        cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", timeout=120,
        env={**os.environ, "PYTHONPATH": str(RAIZ / "src"), "PYTHONIOENCODING": "utf-8"})


@pytest.fixture(scope="module")
def execucao(entrada, tmp_path_factory):
    saida = tmp_path_factory.mktemp("saida")
    inicio = time.perf_counter()
    proc = _rodar(entrada / "clientes_baguncados.xlsx", saida)
    duracao = time.perf_counter() - inicio
    assert proc.returncode == 0, proc.stdout + proc.stderr
    abas = pd.read_excel(saida / "clientes_limpos.xlsx", sheet_name=None, dtype=str, keep_default_na=False)
    return {"saida": saida, "abas": abas, "duracao": duracao, "stdout": proc.stdout}


def test_abas_e_arquivos(execucao):
    assert list(execucao["abas"]) == ["Base_Limpa", "Pendencias", "Alteracoes", "Resumo"]
    assert (execucao["saida"] / "base_limpa.csv").exists()
    assert "Resumo" in execucao["stdout"] and "Qualidade" in execucao["stdout"]


def test_tempo_menor_que_30s(execucao):
    assert execucao["duracao"] < 30


def test_csv_utf8_ponto_e_virgula(execucao):
    bruto = (execucao["saida"] / "base_limpa.csv").read_bytes()
    assert bruto.startswith(b"\xef\xbb\xbf")
    csv = pd.read_csv(execucao["saida"] / "base_limpa.csv", sep=";", dtype=str, encoding="utf-8-sig")
    assert len(csv) == len(execucao["abas"]["Base_Limpa"])
    assert csv["cpf"].dropna().str.fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}").all()
    assert csv["data_nascimento"].dropna().str.fullmatch(r"\d{2}/\d{2}/\d{4}").all()


def test_base_limpa_no_padrao(execucao):
    b = execucao["abas"]["Base_Limpa"]
    assert b["id"].is_unique
    assert b["telefone"].replace("", pd.NA).dropna().str.fullmatch(r"\(\d{2}\) \d{4,5}-\d{4}").all()
    assert b["cep"].replace("", pd.NA).dropna().str.fullmatch(r"\d{5}-\d{3}").all()
    assert b["uf"].str.fullmatch(r"[A-Z]{2}").all()
    assert not b["email"].str.contains(r"[A-Z ]|gmial|hotmial").any()


def test_criterios_de_aceite_da_spec(execucao, entrada):
    abas = execucao["abas"]
    m = avaliar(abas["Base_Limpa"], abas["Pendencias"], carregar_gabarito(entrada / "_gabarito.xlsx"))
    linhas = {l["regra"]: l["percentual"] for l in m["linhas"]}
    assert linhas["CPF"] >= 98
    assert linhas["Telefone"] >= 97
    rej = {r["regra"]: r["percentual"] for r in m["rejeicoes"]}
    assert rej["CPF inválido vai para Pendências"] == 100
    d = m["dedup"]
    assert d["recall"] >= 95 and d["falsos_positivos_pct"] <= 1


def test_log_de_alteracoes(execucao):
    a = execucao["abas"]["Alteracoes"]
    assert list(a.columns) == ["id", "campo", "valor_original", "valor_novo", "regra"]
    assert len(a) > 10000 and (a["regra"] != "").all()


def test_resumo_tem_grafico(execucao):
    wb = load_workbook(execucao["saida"] / "clientes_limpos.xlsx")
    assert len(wb["Resumo"]._charts) >= 1
    assert wb["Base_Limpa"].freeze_panes == "A2"


def test_entrada_inexistente(tmp_path):
    proc = _rodar(tmp_path / "nao_existe.xlsx", tmp_path)
    assert proc.returncode == 2
    assert "não encontrado" in (proc.stdout + proc.stderr)
