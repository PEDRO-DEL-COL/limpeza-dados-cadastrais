"""Testes do gerador de dados fictícios e do gabarito."""
import hashlib

import gerar_dados
import pandas as pd
import pytest


@pytest.fixture(scope="module")
def dados(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("entrada")
    gerar_dados.gerar(pasta)
    sujo = pd.read_excel(pasta / "clientes_baguncados.xlsx", dtype=object)
    gab = pd.read_excel(pasta / "_gabarito.xlsx", sheet_name=None, dtype=str, keep_default_na=False)
    return pasta, sujo, gab


def test_quantidades(dados):
    _, sujo, gab = dados
    assert len(sujo) == 5000
    assert sujo["id"].is_unique
    assert len(gab["Registros"]) == 5000
    assert len(gab["Pessoas"]) == 4000
    assert (gab["Pessoas"]["qtd_registros"] == "2").sum() == 1000


def test_gabarito_cobre_todos_os_tipos(dados):
    _, _, gab = dados
    r = gab["Registros"]
    assert (r["cpf_invalido"] == "True").sum() > 80
    assert set(r["tipo_duplicata"]) == {"", "cpf", "provavel", "revisao"}
    assert (r["nome_suspeito"] == "True").sum() > 0


def test_cpfs_do_gabarito_sao_validos_mas_ficticios(dados):
    _, _, gab = dados
    for cpf in gab["Pessoas"]["cpf"]:
        if not cpf:
            continue
        d = cpf.replace(".", "").replace("-", "")
        assert len(d) == 11 and len(set(d)) > 1
        for n in (9, 10):
            soma = sum(int(d[i]) * (n + 1 - i) for i in range(n))
            assert (soma * 10 % 11) % 10 == int(d[n])


def test_deterministico(tmp_path):
    gerar_dados.gerar(tmp_path / "a")
    gerar_dados.gerar(tmp_path / "b")
    for nome in ("clientes_baguncados.xlsx", "_gabarito.xlsx"):
        h = [hashlib.md5((tmp_path / p / nome).read_bytes()).hexdigest() for p in ("a", "b")]
        assert h[0] == h[1]


def test_base_esta_realmente_suja(dados):
    _, sujo, _ = dados
    nomes = sujo["nome"].dropna().astype(str)
    assert nomes.str.isupper().mean() > 0.2
    assert nomes.str.islower().mean() > 0.05
    assert any(isinstance(v, int) for v in sujo["cpf"].dropna())   # CPF numérico (zeros perdidos)
    assert sujo["email"].dropna().str.contains("gmial|hotmial|hotnail|gnail", regex=True).any()
