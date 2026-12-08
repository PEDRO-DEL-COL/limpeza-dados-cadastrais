"""Limpeza da base inteira contra o gabarito (registros que não são duplicata)."""
import pandas as pd
import pytest

from conftest import HOJE
from limpeza.pipeline import CAMPOS, limpar_base
from limpeza.registro_alteracoes import como_texto


@pytest.fixture(scope="module")
def resultado(bruta):
    return limpar_base(bruta, HOJE)


def _iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else ""


@pytest.mark.parametrize("campo", list(CAMPOS))
def test_campo_bate_com_gabarito(resultado, gabarito, campo):
    base = resultado.base.assign(id=lambda d: d["id"].astype(int)).set_index("id")
    g = gabarito["Registros"].set_index("id")
    unicos = g[g["tipo_duplicata"] == ""]
    obtido = base.loc[unicos.index, campo].map(_iso if campo == "data_nascimento" else str)
    erros = (obtido != unicos[campo]).sum()
    assert erros == 0, f"{campo}: {erros} divergências"


def test_log_tem_uma_linha_por_mudanca(resultado, bruta):
    """Toda célula cujo valor final difere do original precisa estar no log."""
    log = resultado.registro.para_dataframe()
    registrados = set(zip(log["id"].astype(int), log["campo"]))
    base = resultado.base.set_index("id")
    faltando = []
    for linha in bruta.to_dict("records"):
        for campo in CAMPOS:
            antes, depois = como_texto(linha[campo]), como_texto(base.loc[linha["id"], campo])
            if antes != depois and (int(linha["id"]), campo) not in registrados:
                faltando.append((linha["id"], campo))
    assert not faltando


def test_log_tem_as_colunas_da_spec(resultado):
    assert list(resultado.registro.para_dataframe().columns) == [
        "id", "campo", "valor_original", "valor_novo", "regra"]
    assert len(resultado.registro) > 5000


def test_problemas_registrados(resultado, gabarito):
    cpf_ruins = {p["id"] for p in resultado.problemas if p["campo"] == "cpf"}
    esperados = set(gabarito["Registros"].query("cpf_invalido == 'True'")["id"])
    assert esperados <= {int(i) for i in cpf_ruins}
    assert len(cpf_ruins) == len(esperados)
