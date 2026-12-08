"""Fixtures compartilhadas: dados fictícios gerados uma vez por sessão de testes."""
from datetime import date

import gerar_dados
import pandas as pd
import pytest

HOJE = date(2026, 11, 1)  # mesma data de referência do gerador


@pytest.fixture(scope="session")
def entrada(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("dados_entrada")
    gerar_dados.gerar(pasta)
    return pasta


@pytest.fixture(scope="session")
def bruta(entrada):
    return pd.read_excel(entrada / "clientes_baguncados.xlsx", dtype=object)


@pytest.fixture(scope="session")
def gabarito(entrada):
    g = pd.read_excel(entrada / "_gabarito.xlsx", sheet_name=None, dtype=str, keep_default_na=False)
    g["Registros"]["id"] = g["Registros"]["id"].astype(int)
    g["Registros"]["pessoa_id"] = g["Registros"]["pessoa_id"].astype(int)
    g["Pessoas"]["pessoa_id"] = g["Pessoas"]["pessoa_id"].astype(int)
    return g
