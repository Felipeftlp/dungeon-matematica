"""Configuração lida pelo servidor local na inicialização."""

from os import environ
from pathlib import Path


def chave_openai(caminho: Path = Path(".env")) -> str:
    nome = "OPENAI_API_KEY"
    chave = environ.get(nome, "").strip()
    if chave or not caminho.is_file():
        return chave
    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
        campo, separador, valor = linha.strip().removeprefix("export ").partition("=")
        if separador and campo.strip() == nome:
            valor = valor.split("#", 1)[0].strip()
            return valor.strip("\"'")
    return ""
