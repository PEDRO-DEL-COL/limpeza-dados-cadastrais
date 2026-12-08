"""Localização e leitura dos arquivos de configuração (`config/`)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def pasta_config() -> Path:
    """`LIMPEZA_CONFIG` (se definida), senão `config/` do repositório, senão `./config`."""
    env = os.environ.get("LIMPEZA_CONFIG")
    if env:
        return Path(env)
    if (RAIZ / "config").is_dir():
        return RAIZ / "config"
    return Path("config")


def ler_lista(nome: str) -> list[str]:
    """Linhas úteis (sem vazias nem comentários `#`) de um arquivo de `config/`."""
    caminho = pasta_config() / nome
    return [l.strip() for l in caminho.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.lstrip().startswith("#")]


@lru_cache(maxsize=None)
def ddds_validos() -> frozenset[str]:
    return frozenset(ler_lista("ddds_validos.txt"))


@lru_cache(maxsize=None)
def municipios() -> dict[str, tuple[str, str]]:
    """Chave sem acento e minúscula -> (nome oficial, UF)."""
    from unidecode import unidecode
    saida = {}
    for linha in ler_lista("municipios.txt"):
        cidade, uf = (x.strip() for x in linha.split(";"))
        saida[unidecode(cidade).lower()] = (cidade, uf)
    return saida
