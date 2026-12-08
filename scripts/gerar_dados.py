"""Gera a base fictícia de clientes da Clínica Vet Patas & Cia (~5.000 registros bagunçados).

Fluxo: base LIMPA (Faker pt_BR, seed 42) -> base SUJA (erros de propósito) -> GABARITO.

  dados/entrada/clientes_baguncados.xlsx   a base suja, como viria do sistema antigo
  dados/entrada/_gabarito.xlsx             o que a limpeza deveria devolver (por registro e por pessoa)

Composição: 4.000 pessoas únicas + 1.000 registros duplicados (mesma pessoa cadastrada outra vez).
Os CPFs são válidos matematicamente (dígito verificador), mas fictícios (gerados pelo Faker).
O resultado é determinístico: rodar de novo gera arquivos idênticos.

Uso:  python scripts/gerar_dados.py
"""
from __future__ import annotations

import random
import re
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from rapidfuzz import fuzz
from unidecode import unidecode

SEED = 42
RAIZ = Path(__file__).resolve().parents[1]
DATA_FIXA = datetime(2026, 11, 1)
HOJE_REF = date(2026, 11, 1)  # "hoje" fixo, para as idades não mudarem de uma execução para outra

N_PESSOAS = 4000
N_SEM_CPF = 450
N_DUP_A, N_DUP_B, N_DUP_C = 640, 310, 50          # 1.000 duplicatas no total
N_CPF_INVALIDO = 107                              # ~3% dos CPFs
N_PARES_FAMILIA, N_PARES_HOMONIMOS = 25, 30       # armadilhas de falso positivo
N_NOME_UMA_PALAVRA = 16

COLUNAS = ["id", "nome", "cpf", "telefone", "email", "data_nascimento", "cep", "cidade", "uf",
           "origem"]
CAMPOS = ["nome", "cpf", "telefone", "email", "data_nascimento", "cep", "cidade", "uf"]

UF_NOMES = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia",
    "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
    "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
    "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí",
    "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul",
    "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}
DOMINIOS = ["gmail.com"] * 5 + ["hotmail.com"] * 3 + ["outlook.com"] * 2 + [
    "yahoo.com.br", "uol.com.br", "bol.com.br", "icloud.com", "terra.com.br"]
DOMINIOS_ERRADOS = {
    "gmail.com": ["gmial.com", "gmail.con", "gnail.com", "gmai.com", "gmail.cm"],
    "hotmail.com": ["hotmial.com", "hotmail.con", "hotmai.com", "hotnail.com"],
    "outlook.com": ["outlok.com", "outlook.con"],
    "yahoo.com.br": ["yaho.com.br", "yahoo.com.bt"],
    "uol.com.br": ["uol.con.br", "uool.com.br"],
}
PARTICULAS = ["da", "de", "do", "das", "dos"]
SOBRENOMES_APOSTROFO = ["D'Ávila", "D'Angelo", "D'Almeida"]
DDDS_INVALIDOS = ["00", "10", "20", "23", "25", "26", "29", "30", "36", "39", "40", "50", "52",
                  "56", "57", "58", "59", "60", "70", "72", "76", "78", "80", "90"]


# ---------------------------------------------------------------------------
# Config (lidos de config/, para o gerador e o programa usarem as mesmas listas)
# ---------------------------------------------------------------------------
def _ler_lista(caminho: Path) -> list[str]:
    return [l.strip() for l in caminho.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")]


def _carregar_config() -> tuple[list[str], list[tuple[str, str]]]:
    ddds = _ler_lista(RAIZ / "config" / "ddds_validos.txt")
    cidades = [tuple(l.split(";")) for l in _ler_lista(RAIZ / "config" / "municipios.txt")]
    return ddds, cidades  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Pessoas limpas
# ---------------------------------------------------------------------------
def _titulo(nome: str) -> str:
    """Title Case do nome do gerador (partículas em minúsculo)."""
    saida = []
    for i, p in enumerate(nome.split()):
        if i > 0 and p.lower() in PARTICULAS:
            saida.append(p.lower())
        elif "'" in p:
            saida.append("'".join(x[:1].upper() + x[1:] for x in p.split("'")))
        else:
            saida.append(p[:1].upper() + p[1:])
    return " ".join(saida)


def _gerar_nome(fake: Faker, rng: random.Random) -> str:
    partes = [fake.first_name()]
    if rng.random() < 0.3:
        partes.append(fake.first_name())
    for _ in range(rng.choice([1, 2, 2])):
        if rng.random() < 0.04:
            sob = rng.choice(SOBRENOMES_APOSTROFO)
        else:
            sob = fake.last_name()
            if rng.random() < 0.3 and sob.split()[0].lower() not in PARTICULAS:
                sob = f"{rng.choice(PARTICULAS)} {sob}"
        partes.append(sob)
    return _titulo(" ".join(" ".join(partes).split()))


def _gerar_telefone(rng: random.Random, ddds: list[str]) -> str:
    """Telefone canônico (só dígitos): DDD + 9 dígitos (celular) ou DDD + 8 dígitos (fixo)."""
    ddd = rng.choice(ddds)
    if rng.random() < 0.85:
        return ddd + "9" + str(rng.randint(6, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(7))
    return ddd + str(rng.randint(2, 5)) + "".join(str(rng.randint(0, 9)) for _ in range(7))


def _gerar_email(rng: random.Random, nome: str, usados: set[str]) -> str:
    base = [p for p in re.split(r"[^a-z]+", unidecode(nome).lower())
            if p and p not in PARTICULAS]
    sep = rng.choice([".", "_", ""])
    while True:
        user = sep.join([base[0], base[-1]]) if len(base) > 1 else base[0]
        if rng.random() < 0.6:
            user += str(rng.randint(1, 9999))
        email = f"{user}@{rng.choice(DOMINIOS)}"
        if email not in usados:
            usados.add(email)
            return email


def _gerar_cep(rng: random.Random) -> str:
    primeiro = "0" if rng.random() < 0.25 else str(rng.randint(1, 9))
    return primeiro + "".join(str(rng.randint(0, 9)) for _ in range(7))


def _gerar_nascimento(rng: random.Random) -> date:
    idade_dias = rng.randint(18 * 365 + 5, 90 * 365)
    return HOJE_REF - timedelta(days=idade_dias)


def _gerar_pessoas(rng, fake, ddds, cidades) -> list[dict]:
    emails: set[str] = set()
    cpfs: set[str] = set()
    pessoas = []
    for i in range(N_PESSOAS):
        nome = _gerar_nome(fake, rng)
        while True:  # CPF fictício (Faker), válido pelo dígito verificador
            cpf = re.sub(r"\D", "", fake.cpf())
            if cpf not in cpfs and len(set(cpf)) > 1:
                cpfs.add(cpf)
                break
        cidade, uf = rng.choice(cidades)
        pessoas.append({
            "pessoa_id": i + 1, "nome": nome, "cpf": cpf,
            "telefone": _gerar_telefone(rng, ddds) if rng.random() > 0.03 else None,
            "email": _gerar_email(rng, nome, emails) if rng.random() > 0.08 else None,
            "nascimento": _gerar_nascimento(rng) if rng.random() > 0.02 else None,
            "cep": _gerar_cep(rng) if rng.random() > 0.04 else None,
            "cidade": cidade, "uf": uf,
            "papel": "normal", "invalidos": set(),
        })
    return pessoas


# ---------------------------------------------------------------------------
# Formatação "limpa" (padrão esperado no gabarito)
# ---------------------------------------------------------------------------
def fmt_cpf(d: str) -> str:
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"


def fmt_tel(d: str) -> str:
    return f"({d[:2]}) {d[2:7]}-{d[7:]}" if len(d) == 11 else f"({d[:2]}) {d[2:6]}-{d[6:]}"


def fmt_cep(d: str) -> str:
    return f"{d[:5]}-{d[5:]}"


def _cpf_invalido(rng: random.Random, cpf: str) -> str:
    """Troca um dígito (o resultado nunca é um CPF válido) ou vira sequência repetida."""
    if rng.random() < 0.2:
        d = str(rng.randint(0, 9))
        return d * 11
    pos = rng.randint(0, 10)
    novo = str((int(cpf[pos]) + rng.randint(1, 9)) % 10)
    ruim = cpf[:pos] + novo + cpf[pos + 1:]
    return ruim if not _cpf_valido(ruim) else cpf[:10] + str((int(cpf[10]) + 1) % 10)


def _cpf_valido(cpf: str) -> bool:
    if len(cpf) != 11 or len(set(cpf)) == 1:
        return False
    for n in (9, 10):
        soma = sum(int(cpf[i]) * (n + 1 - i) for i in range(n))
        dv = (soma * 10 % 11) % 10
        if dv != int(cpf[n]):
            return False
    return True


# ---------------------------------------------------------------------------
# Sujeira por campo (cada função devolve o valor "como veio" na planilha)
# ---------------------------------------------------------------------------
def _sujar_nome(rng: random.Random, nome: str, estilo: str | None = None) -> str:
    estilo = estilo or rng.choices(["normal", "upper", "lower", "espacos", "ruido"],
                                   [35, 32, 16, 12, 5])[0]
    if estilo == "upper":
        return nome.upper()
    if estilo == "lower":
        return nome.lower()
    if estilo == "espacos":
        partes = nome.split(" ")
        txt = ("  ".join(partes) if rng.random() < 0.5 else " ".join(partes))
        txt = rng.choice(["  ", " ", ""]) + txt + rng.choice(["  ", " ", "\t"])
        return rng.choice([txt, txt.upper(), txt.lower()])
    if estilo == "ruido":
        if rng.random() < 0.5:
            return nome + " " + rng.choice(["2", "123", "(cliente)", "#", "*"])
        pos = rng.randint(1, len(nome) - 1)
        return nome[:pos] + rng.choice(["*", "#", "1", "_"]) + nome[pos:]
    return nome


def _sujar_cpf(rng: random.Random, cpf: str):
    r = rng.random()
    if r < 0.40:
        return fmt_cpf(cpf)
    if r < 0.70:
        return cpf
    if r < 0.88:
        return int(cpf)                      # número no Excel: os zeros à esquerda somem
    return cpf.lstrip("0") if cpf.startswith("0") else f" {fmt_cpf(cpf)} "


def _sujar_telefone(rng: random.Random, tel: str):
    ddd, local = tel[:2], tel[2:]
    celular = len(local) == 9
    r = rng.random()
    if celular and r < 0.05:                 # celular antigo, 8 dígitos (sem o 9)
        return ddd + local[1:]
    if r < 0.17:
        return int(tel)
    if r < 0.28:
        return tel
    if r < 0.40:
        return f"({ddd}){local[:-4]}-{local[-4:]}"
    if r < 0.55:
        return f"({ddd}) {local[:-4]}-{local[-4:]}"
    if r < 0.65:
        espacado = (f"{local[0]} {local[1:5]} {local[5:]}" if celular
                    else f"{local[:4]} {local[4:]}")
        return f"+55 {ddd} {espacado}"
    if r < 0.75:
        return f"{ddd} {local[:-4]}-{local[-4:]}"
    if r < 0.80:
        return "0" + tel
    if r < 0.85:
        return f"+55{tel}"
    return f"{ddd}{local}" if r < 0.93 else f"({ddd}) {local}"


def _sujar_email(rng: random.Random, email: str) -> str:
    user, dominio = email.split("@")
    if dominio in DOMINIOS_ERRADOS and rng.random() < 0.12:
        dominio = rng.choice(DOMINIOS_ERRADOS[dominio])
    txt = f"{user}@{dominio}"
    r = rng.random()
    if r < 0.12:
        txt = txt.upper()
    elif r < 0.17:
        txt = txt.title()
    if rng.random() < 0.06:
        txt = rng.choice([" ", "  "]) + txt + rng.choice([" ", "  "])
    return txt


def _sujar_data(rng: random.Random, d: date):
    r = rng.random()
    if r < 0.40:
        return d.strftime("%d/%m/%Y")
    if r < 0.55:
        return d.strftime("%d-%m-%y")
    if r < 0.80:
        return d.strftime("%Y-%m-%d")
    return (d - date(1899, 12, 30)).days     # serial do Excel


def _sujar_cep(rng: random.Random, cep: str):
    r = rng.random()
    if r < 0.50:
        return fmt_cep(cep)
    if r < 0.70:
        return cep
    if r < 0.90:
        return int(cep)                      # zeros à esquerda perdidos
    return f"{cep[:2]}.{cep[2:5]}-{cep[5:]}"


def _sujar_cidade(rng: random.Random, cidade: str) -> str:
    r = rng.random()
    if r < 0.55:
        return cidade
    if r < 0.70:
        return cidade.upper()
    if r < 0.82:
        return cidade.lower()
    if r < 0.92:
        return unidecode(cidade)             # perdeu os acentos
    import unicodedata
    return unicodedata.normalize("NFD", cidade)  # acento "solto" (decomposto)


def _sujar_uf(rng: random.Random, uf: str) -> str:
    r = rng.random()
    if r < 0.68:
        return uf
    if r < 0.78:
        return uf.lower()
    nome = UF_NOMES[uf]
    if r < 0.90:
        return nome
    return rng.choice([nome.upper(), unidecode(nome).lower()])


# ---------------------------------------------------------------------------
# Variações de nome para duplicatas
# ---------------------------------------------------------------------------
def _norm(nome: str) -> str:
    return " ".join(re.sub(r"[^a-z ]", "", unidecode(nome).lower()).split())


def _abreviar(nome: str, rng: random.Random) -> str:
    """'Maria Aparecida da Silva' -> 'Ma. Aparecida da Silva' ou 'Maria A. da Silva'."""
    partes = nome.split()
    if len(partes[0]) > 3 and rng.random() < 0.6:
        partes[0] = partes[0][:2] + "."
    elif len(partes) >= 3 and partes[1].lower() not in PARTICULAS:
        partes[1] = partes[1][0] + "."
    else:
        partes[0] = partes[0][:2] + "."
    return " ".join(partes)


def _sem_nome_do_meio(nome: str) -> str | None:
    partes = nome.split()
    nucleo = [i for i, p in enumerate(partes) if p.lower() not in PARTICULAS]
    if len(nucleo) >= 3:
        del partes[nucleo[1]]
        return " ".join(partes)
    return None


def _variar_nome_a(rng: random.Random, nome: str) -> str:
    """Duplicata de mesmo CPF: o nome pode vir bem diferente."""
    r = rng.random()
    if r < 0.35:
        v = _abreviar(nome, rng)
    elif r < 0.55:
        v = _sem_nome_do_meio(nome) or unidecode(nome)
    elif r < 0.80:
        v = unidecode(nome)
    else:
        v = nome
    return _sujar_nome(rng, v, rng.choice(["upper", "lower", "normal", "espacos"]))


def _variar_nome_b(rng: random.Random, nome: str) -> tuple[str, bool]:
    """Duplicata sem CPF: nome 'muito parecido' (similaridade >= 90). Devolve (nome, tem_erro)."""
    v, erro = nome, False
    r = rng.random()
    if r < 0.5:
        v = unidecode(nome)
    elif r < 0.75 and len(_norm(nome)) >= 14:
        pos = rng.randint(1, len(nome) - 2)
        if nome[pos] not in " '" and nome[pos - 1] != " ":
            if rng.random() < 0.5:
                v = nome[:pos] + nome[pos + 1:]                         # letra a menos
            else:
                v = nome[:pos] + rng.choice("aeiors") + nome[pos + 1:]  # letra trocada
            erro = _norm(v) != _norm(nome)
    return _sujar_nome(rng, v, rng.choice(["upper", "lower", "normal", "espacos"])), erro


def _variar_nome_c(rng: random.Random, nome: str) -> str:
    """Quase duplicata: similaridade entre 82 e 89 (vai para revisão humana)."""
    base = _norm(nome)
    for _ in range(500):
        v = list(base)
        for _ in range(rng.randint(2, 4)):
            pos = rng.randrange(1, len(v))
            if v[pos] == " ":
                continue
            if rng.random() < 0.5:
                v[pos] = rng.choice("aeioulnrst")
            else:
                del v[pos]
        cand = "".join(v)
        if 82 <= fuzz.ratio(base, cand) < 89.5 and "  " not in cand and not cand.startswith(" "):
            return _sujar_nome(rng, cand.title(), rng.choice(["normal", "upper", "lower"]))
    return _sujar_nome(rng, nome[:-3], "normal")


# ---------------------------------------------------------------------------
# Montagem dos registros
# ---------------------------------------------------------------------------
def _linha(rng, p: dict, papel_linha: str, *, nome_sujo: str, omitir: set[str],
           origem: str, invalidos: set[str]) -> tuple[dict, dict]:
    """Devolve (linha suja, valores esperados). `invalidos`: campos com defeito sem conserto."""
    esp = {c: "" for c in CAMPOS}
    esp["nome"] = p["nome"]
    sujo: dict = {"nome": nome_sujo}

    # CPF
    if p["cpf"] and "cpf" not in omitir:
        if "cpf" in invalidos:
            sujo["cpf"] = _sujar_cpf(rng, _cpf_invalido(rng, p["cpf"]))
        else:
            sujo["cpf"] = _sujar_cpf(rng, p["cpf"])
            esp["cpf"] = fmt_cpf(p["cpf"])

    # Telefone
    if p["telefone"] and "telefone" not in omitir:
        tel = p["telefone"]
        if "telefone_sem_ddd" in invalidos:
            local = tel[2:]
            sujo["telefone"] = f"{local[:-4]}-{local[-4:]}"
        elif "telefone_ddd" in invalidos:
            sujo["telefone"] = _sujar_telefone(rng, rng.choice(DDDS_INVALIDOS) + tel[2:])
        else:
            sujo["telefone"] = _sujar_telefone(rng, tel)
            esp["telefone"] = fmt_tel(tel)

    # E-mail
    if p["email"] and "email" not in omitir:
        if "email" in invalidos:
            user, dom = p["email"].split("@")
            sujo["email"] = rng.choice([f"{user}.{dom}", f"{user}@@{dom}", f"{user}@", f"{user} {dom}"])
        else:
            sujo["email"] = _sujar_email(rng, p["email"])
            esp["email"] = p["email"]

    # Data de nascimento
    if p["nascimento"] and "data_nascimento" not in omitir:
        if "data_nascimento" in invalidos:
            tipo = rng.choice(["futura", "antiga", "impossivel"])
            if tipo == "futura":
                sujo["data_nascimento"] = f"{rng.randint(2028, 2040)}-0{rng.randint(1, 9)}-1{rng.randint(0, 9)}"
            elif tipo == "antiga":
                sujo["data_nascimento"] = f"{rng.randint(1,28):02d}/0{rng.randint(1, 9)}/{rng.randint(1890, 1910)}"
            else:
                sujo["data_nascimento"] = rng.choice(["31/02/1985", "30/02/1990", "29/02/1999", "31/04/1978"])
        else:
            sujo["data_nascimento"] = _sujar_data(rng, p["nascimento"])
            esp["data_nascimento"] = p["nascimento"].isoformat()

    # CEP
    if p["cep"] and "cep" not in omitir:
        if "cep" in invalidos:
            sujo["cep"] = rng.choice(["1234", "123456789", "00000-00", "ABC12-345"])
        else:
            sujo["cep"] = _sujar_cep(rng, p["cep"])
            esp["cep"] = fmt_cep(p["cep"])

    # Cidade e UF (sempre presentes; a UF inválida é recuperada pela cidade)
    sujo["cidade"] = _sujar_cidade(rng, p["cidade"])
    esp["cidade"] = p["cidade"]
    if "uf" in invalidos:
        sujo["uf"] = rng.choice(["XX", "0", "S P", "??"])
    else:
        sujo["uf"] = _sujar_uf(rng, p["uf"])
    esp["uf"] = p["uf"]

    sujo["origem"] = origem
    return sujo, esp


def gerar_registros(seed: int = SEED):
    """Devolve (linhas sujas, gabarito de registros). Tudo determinístico."""
    rng = random.Random(seed)
    fake = Faker("pt_BR")
    Faker.seed(seed)
    fake.seed_instance(seed)
    ddds, cidades = _carregar_config()
    pessoas = _gerar_pessoas(rng, fake, ddds, cidades)

    ordem = list(range(N_PESSOAS))
    rng.shuffle(ordem)
    sem_cpf = ordem[:N_SEM_CPF]
    com_cpf = ordem[N_SEM_CPF:]
    for i in sem_cpf:  # sem CPF, mas sempre com telefone e e-mail (chaves da deduplicação)
        p = pessoas[i]
        p["cpf"] = None
        if not p["telefone"]:
            p["telefone"] = _gerar_telefone(rng, ddds)
        if not p["email"]:
            p["email"] = _gerar_email(rng, p["nome"], set())

    papeis: dict[int, str] = {}
    familia = sem_cpf[:2 * N_PARES_FAMILIA]
    for k in range(N_PARES_FAMILIA):  # "Maria Souza" x "Mario Souza": mesmo telefone, pessoas diferentes
        a, b = pessoas[familia[2 * k]], pessoas[familia[2 * k + 1]]
        nome = a["nome"]
        alvo = next((c for c in nome if c in "aeo"), None)
        trocas = {"a": "o", "o": "a", "e": "a"}
        b["nome"] = nome.replace(alvo, trocas[alvo], 1) if alvo else nome + "o"
        if fuzz.ratio(_norm(a["nome"]), _norm(b["nome"])) < 90:
            b["nome"] = a["nome"] + "o"
        b["telefone"] = a["telefone"]
        b["nascimento"] = a["nascimento"] or _gerar_nascimento(rng)
        a["nascimento"] = a["nascimento"] or b["nascimento"] - timedelta(days=4000)
        while b["nascimento"] == a["nascimento"]:
            b["nascimento"] = b["nascimento"] + timedelta(days=rng.randint(200, 3000))
        papeis[familia[2 * k]] = papeis[familia[2 * k + 1]] = "familia"
    for i in sem_cpf[2 * N_PARES_FAMILIA:2 * N_PARES_FAMILIA + N_DUP_B]:
        papeis[i] = "dup_b"
    ini_c = 2 * N_PARES_FAMILIA + N_DUP_B
    for i in sem_cpf[ini_c:ini_c + N_DUP_C]:
        papeis[i] = "dup_c"
    for i in com_cpf[:N_DUP_A]:
        papeis[i] = "dup_a"
    resto = com_cpf[N_DUP_A:]
    for i in resto[:N_CPF_INVALIDO]:
        papeis[i] = "cpf_invalido"
        pessoas[i]["invalidos"].add("cpf")
    resto = resto[N_CPF_INVALIDO:]
    hom = resto[:2 * N_PARES_HOMONIMOS]
    for k in range(N_PARES_HOMONIMOS):  # homônimos: mesmo nome, CPFs e dados diferentes
        pessoas[hom[2 * k + 1]]["nome"] = pessoas[hom[2 * k]]["nome"]
        papeis[hom[2 * k]] = papeis[hom[2 * k + 1]] = "homonimo"
    resto = resto[2 * N_PARES_HOMONIMOS:]
    for i in resto[:N_NOME_UMA_PALAVRA]:
        p = pessoas[i]
        p["nome"] = p["nome"].split()[0]
        papeis[i] = "nome_uma_palavra"

    # Defeitos sem conserto (só em quem não é duplicado): telefone, e-mail, data, CEP, UF
    plain = [i for i in range(N_PESSOAS) if papeis.get(i) in (None, "cpf_invalido", "homonimo")]
    for i in plain:
        p = pessoas[i]
        r = rng.random()
        if p["telefone"] and r < 0.02:
            p["invalidos"].add("telefone_sem_ddd")
        elif p["telefone"] and r < 0.032:
            p["invalidos"].add("telefone_ddd")
        if p["email"] and rng.random() < 0.012:
            p["invalidos"].add("email")
        if p["nascimento"] and rng.random() < 0.012:
            p["invalidos"].add("data_nascimento")
        if p["cep"] and rng.random() < 0.012:
            p["invalidos"].add("cep")
        if rng.random() < 0.005:
            p["invalidos"].add("uf")

    linhas: list[dict] = []   # cada item: {"pessoa_id", "tipo", "sujo", "esperado"}
    for i, p in enumerate(pessoas):
        papel = papeis.get(i, "normal")
        p["papel"] = papel
        origem = rng.choices(["Sistema antigo", "Planilha", "WhatsApp"], [55, 30, 15])[0]
        sujo, esp = _linha(rng, p, "original", nome_sujo=_sujar_nome(rng, p["nome"]),
                           omitir=set(), origem=origem, invalidos=p["invalidos"])
        linhas.append({"pessoa_id": p["pessoa_id"], "tipo": "original", "sujo": sujo, "esperado": esp,
                       "papel": papel})
        if papel not in ("dup_a", "dup_b", "dup_c"):
            continue
        omitir: set[str] = set()
        if papel == "dup_a":
            nome_dup = _variar_nome_a(rng, p["nome"])
            origem_dup = rng.choice(["Planilha", "WhatsApp"])
            livres = ["telefone", "email", "data_nascimento", "cep"]
        else:
            chave = rng.choice(["ambos", "telefone", "email"]) if papel == "dup_b" \
                else rng.choice(["telefone", "telefone", "telefone", "email"])
            if papel == "dup_b":
                nome_dup, com_erro = _variar_nome_b(rng, p["nome"])
            else:
                nome_dup, com_erro = _variar_nome_c(rng, p["nome"]), False
            origem_dup = "WhatsApp" if com_erro else rng.choice(["Planilha", "WhatsApp"])
            if chave == "telefone":
                omitir.add("email")
            elif chave == "email":
                omitir.add("telefone")
            livres = ["data_nascimento", "cep"]
        for campo in livres:
            if rng.random() < 0.25:
                omitir.add(campo)
        sujo, esp = _linha(rng, p, papel, nome_sujo=nome_dup, omitir=omitir, origem=origem_dup,
                           invalidos=set())
        linhas.append({"pessoa_id": p["pessoa_id"], "tipo": papel, "sujo": sujo, "esperado": esp,
                       "papel": papel})
    rng.shuffle(linhas)
    for n, l in enumerate(linhas, start=1):
        l["id"] = n
    return linhas, pessoas


def montar_tabelas(linhas: list[dict], pessoas: list[dict]):
    """Constrói os DataFrames: base suja, gabarito por registro e gabarito por pessoa."""
    sujo = pd.DataFrame([{"id": l["id"], **{c: l["sujo"].get(c) for c in COLUNAS[1:]}}
                         for l in linhas], columns=COLUNAS)

    por_pessoa: dict[int, list[dict]] = {}
    for l in linhas:
        por_pessoa.setdefault(l["pessoa_id"], []).append(l)
    papel_pessoa = {p["pessoa_id"]: p["papel"] for p in pessoas}
    tipo_dup = {"dup_a": "cpf", "dup_b": "provavel", "dup_c": "revisao"}

    regs = []
    for l in linhas:
        p = pessoas[l["pessoa_id"] - 1]
        papel = papel_pessoa[l["pessoa_id"]]
        regs.append({
            "id": l["id"], "pessoa_id": l["pessoa_id"],
            **{c: l["esperado"][c] for c in CAMPOS},
            "cpf_invalido": "cpf" in p["invalidos"] and l["tipo"] == "original",
            "telefone_invalido": bool(p["invalidos"] & {"telefone_sem_ddd", "telefone_ddd"})
            and l["tipo"] == "original",
            "email_invalido": "email" in p["invalidos"] and l["tipo"] == "original",
            "data_invalida": "data_nascimento" in p["invalidos"] and l["tipo"] == "original",
            "cep_invalido": "cep" in p["invalidos"] and l["tipo"] == "original",
            "nome_suspeito": papel == "nome_uma_palavra",
            "tipo_duplicata": tipo_dup.get(papel, ""),
            "familia_ou_homonimo": papel in ("familia", "homonimo"),
        })
    registros = pd.DataFrame(regs)

    ps = []
    for pid, ls in sorted(por_pessoa.items()):
        ls = sorted(ls, key=lambda x: x["id"])
        esp = {}
        for c in CAMPOS:  # esperado após a junção: primeiro valor preenchido entre os registros
            esp[c] = next((x["esperado"][c] for x in ls if x["esperado"][c]), "")
        esp["nome"] = pessoas[pid - 1]["nome"]
        ps.append({"pessoa_id": pid, "qtd_registros": len(ls),
                   "tipo_duplicata": tipo_dup.get(papel_pessoa[pid], ""),
                   "ids": ";".join(str(x["id"]) for x in ls), **esp})
    return sujo, registros, pd.DataFrame(ps)


# ---------------------------------------------------------------------------
# Escrita dos .xlsx (idênticos a cada geração)
# ---------------------------------------------------------------------------
def _fixar_zip(caminho: Path) -> None:
    with zipfile.ZipFile(caminho) as z:
        itens = [(i.filename, z.read(i.filename)) for i in z.infolist()]
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dados in itens:
            if nome == "docProps/core.xml":
                dados = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>2026-11-01T00:00:00Z", dados)
            info = zipfile.ZipInfo(nome, date_time=(2026, 11, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, dados)


def _salvar(wb: Workbook, caminho: Path, autor: str) -> None:
    wb.properties.creator = autor
    wb.properties.lastModifiedBy = autor
    wb.properties.created = DATA_FIXA
    wb.properties.modified = DATA_FIXA
    wb.save(caminho)
    _fixar_zip(caminho)


def _valor(v):
    if v is None or (not isinstance(v, (str, int, bool)) and pd.isna(v)):
        return None
    if hasattr(v, "item"):
        v = v.item()
    return v


def _escrever_aba(wb: Workbook, nome: str, df: pd.DataFrame, texto: bool = False) -> None:
    ws = wb.create_sheet(nome)
    ws.append(list(df.columns))
    for c in ws[1]:
        c.font = Font(bold=True)
    for linha in df.itertuples(index=False, name=None):
        ws.append([_valor(v) for v in linha])
    for j, col in enumerate(df.columns, start=1):
        largura = max([len(str(col))] + [len(str(v)) for v in df[col].head(300)])
        ws.column_dimensions[get_column_letter(j)].width = min(largura + 2, 45)
    ws.freeze_panes = "A2"


def gerar(destino: Path | str = RAIZ / "dados" / "entrada", seed: int = SEED) -> dict:
    """Gera `clientes_baguncados.xlsx` e `_gabarito.xlsx` em `destino`. Devolve um resumo."""
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    linhas, pessoas = gerar_registros(seed)
    sujo, registros, pessoas_df = montar_tabelas(linhas, pessoas)

    wb = Workbook()
    wb.remove(wb.active)
    _escrever_aba(wb, "Clientes", sujo)
    _salvar(wb, destino / "clientes_baguncados.xlsx", "Clínica Vet Patas & Cia")

    wb = Workbook()
    wb.remove(wb.active)
    _escrever_aba(wb, "Registros", registros)
    _escrever_aba(wb, "Pessoas", pessoas_df)
    _salvar(wb, destino / "_gabarito.xlsx", "Clínica Vet Patas & Cia")
    return {"registros": len(sujo), "pessoas": len(pessoas_df), "destino": destino}


def main() -> int:
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    r = gerar()
    print(f"Gerados {r['registros']} registros ({r['pessoas']} pessoas únicas) em {r['destino']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
