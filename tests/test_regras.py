"""Testes das regras de limpeza (funções puras)."""
from datetime import date

import pytest

from limpeza.regras import CORRIGIDO, INVALIDO, OK, SUSPEITO, VAZIO
from limpeza.regras.data import limpar_data
from limpeza.regras.documento import (cnpj_valido, cpf_valido, limpar_documento)
from limpeza.regras.email import limpar_email
from limpeza.regras.endereco import limpar_cep, limpar_cidade, limpar_uf, uf_da_cidade
from limpeza.regras.nome import limpar_nome
from limpeza.regras.telefone import limpar_telefone

HOJE = date(2026, 11, 1)


# ------------------------------------------------------------------ CPF / CNPJ
@pytest.mark.parametrize("cpf", ["52998224725", "11144477735", "12345678909"])
def test_cpf_valido(cpf):
    assert cpf_valido(cpf)


@pytest.mark.parametrize("cpf", ["52998224724", "11111111111", "00000000000", "123", "abcdefghijk"])
def test_cpf_invalido(cpf):
    assert not cpf_valido(cpf)


def test_cnpj():
    assert cnpj_valido("11222333000181")
    assert not cnpj_valido("11222333000182")
    assert not cnpj_valido("00000000000000")


def test_documento_formatos():
    assert limpar_documento("529.982.247-25") == ("529.982.247-25", OK, "")
    assert limpar_documento("52998224725")[0] == "529.982.247-25"
    assert limpar_documento(" 529.982.247-25 ")[1] == CORRIGIDO
    assert limpar_documento(52998224725)[0] == "529.982.247-25"


def test_documento_zeros_a_esquerda():
    # 012.345.678-90 não é válido; usa um CPF que começa com zero
    cpf = "00000000191"  # CPF válido com zeros à esquerda
    assert cpf_valido(cpf)
    novo, status, msg = limpar_documento(int(cpf))
    assert (novo, status) == ("000.000.001-91", CORRIGIDO)
    assert "zeros" in msg


def test_documento_invalido():
    assert limpar_documento("111.111.111-11")[:2] == ("", INVALIDO)
    assert limpar_documento("529.982.247-24")[:2] == ("", INVALIDO)
    assert limpar_documento("abc")[:2] == ("", INVALIDO)
    assert limpar_documento("")[1] == VAZIO
    assert limpar_documento(None)[1] == VAZIO


def test_documento_cnpj():
    assert limpar_documento("11222333000181")[0] == "11.222.333/0001-81"


# ------------------------------------------------------------------ nome
def test_nome_title_case_com_excecoes():
    assert limpar_nome("MARIA DA SILVA")[0] == "Maria da Silva"
    assert limpar_nome("joão d'ávila")[0] == "João D'Ávila"
    assert limpar_nome("ana DOS santos e souza")[0] == "Ana dos Santos e Souza"
    assert limpar_nome("Maria da Silva") == ("Maria da Silva", OK, "")


def test_nome_espacos_e_simbolos():
    assert limpar_nome("  maria   souza  ")[0] == "Maria Souza"
    assert limpar_nome("Maria Souza 123")[0] == "Maria Souza"
    assert limpar_nome("Ma*ria #Souza")[0] == "Maria Souza"
    assert limpar_nome("Ma. da Silva")[0] == "Ma. da Silva"
    assert limpar_nome("Maria Souza (cliente)")[0] == "Maria Souza"


def test_nome_uma_palavra_e_suspeito():
    novo, status, _ = limpar_nome("VITOR")
    assert (novo, status) == ("Vitor", SUSPEITO)
    assert limpar_nome("   ")[1] == VAZIO


# ------------------------------------------------------------------ telefone
@pytest.mark.parametrize("entrada", [
    "11987654321", 11987654321, "(11)98765-4321", "(11) 98765-4321",
    "+55 11 9 8765 4321", "11 98765-4321", "011987654321", "+5511987654321", "1187654321"])
def test_telefone_celular_formatos(entrada):
    assert limpar_telefone(entrada)[0] == "(11) 98765-4321"


def test_telefone_fixo_e_sem_ddd():
    assert limpar_telefone("1134567890")[0] == "(11) 3456-7890"
    assert limpar_telefone("8765-4321")[:2] == ("", INVALIDO)
    assert limpar_telefone("98765-4321")[:2] == ("", INVALIDO)


def test_telefone_ddd_invalido_e_status():
    assert limpar_telefone("20987654321")[:2] == ("", INVALIDO)
    assert limpar_telefone("(11) 98765-4321")[1] == OK
    assert "9º dígito" in limpar_telefone("1187654321")[2]
    assert limpar_telefone("12345")[1] == INVALIDO


# ------------------------------------------------------------------ e-mail
def test_email_minusculo_e_trim():
    assert limpar_email("  MARIA@GMAIL.COM ")[0] == "maria@gmail.com"
    assert limpar_email("maria@gmail.com") == ("maria@gmail.com", OK, "")


@pytest.mark.parametrize("errado,certo", [
    ("a@gmial.com", "a@gmail.com"), ("a@hotmial.com", "a@hotmail.com"),
    ("a@gmail.con", "a@gmail.com"), ("a@hotnail.com", "a@hotmail.com"),
    ("a@yaho.com.br", "a@yahoo.com.br"), ("a@uol.con.br", "a@uol.com.br")])
def test_email_corrige_dominio(errado, certo):
    novo, status, msg = limpar_email(errado)
    assert novo == certo and status == CORRIGIDO and "domínio corrigido" in msg


def test_email_invalido_e_dominio_legitimo_preservado():
    assert limpar_email("maria.gmail.com")[:2] == ("", INVALIDO)
    assert limpar_email("maria@@gmail.com")[:2] == ("", INVALIDO)
    assert limpar_email("a@gmail.com.br")[0] == "a@gmail.com.br"
    assert limpar_email("a@empresa.com.br")[0] == "a@empresa.com.br"


# ------------------------------------------------------------------ data
def test_data_formatos():
    esperado = date(1985, 3, 7)
    assert limpar_data("07/03/1985", HOJE) == (esperado, OK, "")
    assert limpar_data("07-03-85", HOJE)[0] == esperado
    assert limpar_data("1985-03-07", HOJE)[0] == esperado
    assert limpar_data(31113, HOJE)[0] == esperado           # serial do Excel
    assert limpar_data("31113", HOJE)[0] == esperado
    assert limpar_data(esperado, HOJE)[:2] == (esperado, OK)


def test_data_ano_dois_digitos():
    assert limpar_data("10-12-08", HOJE)[0] == date(2008, 12, 10)
    assert limpar_data("10-12-45", HOJE)[0] == date(1945, 12, 10)


def test_data_invalidas():
    assert limpar_data("2031-05-04", HOJE)[:2] == ("", INVALIDO)       # futura
    assert limpar_data("10/05/1890", HOJE)[:2] == ("", INVALIDO)       # idade > 110
    assert limpar_data("31/02/1990", HOJE)[:2] == ("", INVALIDO)       # não existe
    assert limpar_data("abc", HOJE)[:2] == ("", INVALIDO)
    assert limpar_data("", HOJE)[1] == VAZIO


# ------------------------------------------------------------------ endereço
def test_cep():
    assert limpar_cep("01234-567") == ("01234-567", OK, "")
    assert limpar_cep(1234567)[0] == "01234-567"
    assert limpar_cep("01.234-567")[0] == "01234-567"
    assert limpar_cep("1234")[:2] == ("", INVALIDO)
    assert limpar_cep("ABC12-345")[:2] == ("", INVALIDO)
    assert limpar_cep("00000-00")[:2] == ("", INVALIDO)


def test_uf():
    assert limpar_uf("sp")[0] == "SP"
    assert limpar_uf("São Paulo")[0] == "SP"
    assert limpar_uf("RIO GRANDE DO SUL")[0] == "RS"
    assert limpar_uf("rio de janeiro")[0] == "RJ"
    assert limpar_uf("XX")[:2] == ("", INVALIDO)
    assert limpar_uf("SP") == ("SP", OK, "")


def test_cidade():
    assert limpar_cidade("SAO PAULO")[0] == "São Paulo"
    assert limpar_cidade("belo horizonte")[0] == "Belo Horizonte"
    assert limpar_cidade("São Paulo")[0] == "São Paulo"        # acento decomposto
    assert limpar_cidade("Cidade Nova do Sul")[0] == "Cidade Nova do Sul"
    assert uf_da_cidade("Campinas") == "SP"
    assert uf_da_cidade("Xique") == ""
