"""Deduplicação: mini-base de 10 linhas com casos conhecidos e métricas contra o gabarito."""
from datetime import date

import pandas as pd
import pytest

from conftest import HOJE
from limpeza.deduplicacao import deduplicar, normalizar_nome
from limpeza.pipeline import processar
from limpeza.precisao import avaliar, carregar_gabarito

COLUNAS = ["id", "nome", "cpf", "telefone", "email", "data_nascimento", "cep", "cidade", "uf", "origem"]


def linha(id_, nome, cpf="", tel="", email="", nasc="", cep="", cidade="São Paulo", uf="SP",
          origem="Planilha"):
    return [id_, nome, cpf, tel, email, nasc, cep, cidade, uf, origem]


@pytest.fixture
def mini():
    """10 linhas: 1=2 (mesmo CPF), 3=4 (nome parecido + telefone), 5/6 homônimos com CPFs
    diferentes, 7/8 pai e filho (mesmo telefone, nascimento diferente), 9/10 quase duplicata."""
    return pd.DataFrame([
        linha(1, "Maria da Silva", cpf="529.982.247-25", tel="(11) 98765-4321", origem="Sistema antigo"),
        linha(2, "Ma. da Silva", cpf="529.982.247-25", email="maria@gmail.com", cep="01234-567"),
        linha(3, "João Pereira Santos", tel="(21) 99999-1111", email="joao@gmail.com"),
        linha(4, "Joao Pereira Santos", tel="(21) 99999-1111", nasc=date(1980, 1, 1)),
        linha(5, "Ana Souza", cpf="111.444.777-35", tel="(31) 98888-2222"),
        linha(6, "Ana Souza", cpf="529.982.247-25".replace("529.982.247-25", "123.456.789-09"),
              tel="(31) 98888-3333"),
        linha(7, "Carlos Almeida", tel="(41) 97777-1234", nasc=date(1960, 5, 5)),
        linha(8, "Carlos Almeido", tel="(41) 97777-1234", nasc=date(1990, 6, 6)),
        linha(9, "Fernanda Oliveira Lima", tel="(51) 96666-5555"),
        linha(10, "Fernanda Olivera Limas Neto", tel="(51) 96666-5555"),
    ], columns=COLUNAS)


def test_normalizar_nome():
    assert normalizar_nome("  JOÃO   D'Ávila ") == "joao davila"


def test_mini_base(mini):
    r = deduplicar(mini)
    assert len(r.base) == 8
    por_id = r.base.set_index("id")
    # 1 e 2: mesmo CPF -> junta, fica o registro mais completo e preenche os vazios
    m = por_id.loc[1] if 1 in por_id.index else por_id.loc[2]
    assert m["nome"] == "Maria da Silva" and m["email"] == "maria@gmail.com" and m["cep"] == "01234-567"
    assert m["ids_mesclados"] == "1;2"
    # 3 e 4: sem CPF, nome 100% parecido e mesmo telefone -> junta
    assert por_id.loc[[i for i in (3, 4) if i in por_id.index][0], "ids_mesclados"] == "3;4"
    # homônimos com CPFs diferentes e pai/filho (nascimentos diferentes) NÃO juntam
    for i in (5, 6, 7, 8):
        assert i in por_id.index
    assert r.destino[1] == r.destino[2] and r.destino[3] == r.destino[4]
    assert r.destino[5] != r.destino[6] and r.destino[7] != r.destino[8]


def test_mini_base_revisao(mini):
    r = deduplicar(mini)
    pares = {(x["id_a"], x["id_b"]) for x in r.revisoes}
    assert (9, 10) in pares
    assert 9 in set(r.base["id"]) and 10 in set(r.base["id"])


def test_nome_uma_palavra_nunca_junta():
    df = pd.DataFrame([linha(1, "Maria", tel="(11) 98765-4321"), linha(2, "Maria", tel="(11) 98765-4321")],
                      columns=COLUNAS)
    assert len(deduplicar(df).base) == 2


# ----------------------------------------------------------------------------- gabarito
@pytest.fixture(scope="module")
def metricas(bruta, entrada):
    r = processar(bruta, HOJE)
    return r, avaliar(r.base, r.pendencias, carregar_gabarito(entrada / "_gabarito.xlsx"))


def test_recall_e_falsos_positivos(metricas):
    d = metricas[1]["dedup"]
    assert d["duplicatas_gabarito"] == 950
    assert d["recall"] >= 95
    assert d["falsos_positivos_pct"] <= 1


def test_cpf_e_telefone(metricas):
    linhas = {l["regra"]: l for l in metricas[1]["linhas"]}
    assert linhas["CPF"]["percentual"] >= 98
    assert linhas["Telefone"]["percentual"] >= 97


def test_invalidos_vao_para_pendencias(metricas):
    rej = {r["regra"]: r for r in metricas[1]["rejeicoes"]}
    assert rej["CPF inválido vai para Pendências"]["percentual"] == 100
    assert all(r["percentual"] >= 99 for r in rej.values())


def test_quase_duplicatas_vao_para_revisao(metricas):
    d = metricas[1]["dedup"]
    assert d["revisoes_em_pendencias"] >= 0.9 * d["revisoes_gabarito"]


def test_demais_campos(metricas):
    for l in metricas[1]["linhas"]:
        assert l["percentual"] >= 99, l


def test_tempo(metricas):
    assert metricas[0].segundos < 30
