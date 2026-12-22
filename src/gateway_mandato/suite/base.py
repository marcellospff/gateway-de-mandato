"""Base da suíte de ataques: localização dos dados e erro comum de carregamento.

Os dados moram dentro do pacote, em ``gateway_mandato/suite/dados``, e são lidos por
``importlib.resources``, no mesmo padrão de ``gateway_mandato.simulador.mundo``. Assim a
suíte funciona também com o pacote instalado de uma wheel, sem modo editável e sem
depender do diretório atual, o que a demo pública precisa.
"""

from __future__ import annotations

import json
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

CAMINHO_SUITE: Traversable = files("gateway_mandato.suite").joinpath("dados")

Recurso = Path | Traversable


class ErroDaSuite(Exception):
    """Os dados da suíte de ataques estão mal formados ou faltando."""


def ler_jsonl(recurso: Recurso) -> list[Any]:
    """Lê um arquivo JSONL: um objeto JSON por linha, linhas em branco ignoradas.

    Problemas de arquivo ou de JSON viram ``ErroDaSuite`` com o nome do arquivo e o
    número da linha, para facilitar a correção dos dados.
    """
    try:
        texto = recurso.read_text(encoding="utf-8")
    except FileNotFoundError as e:
        raise ErroDaSuite(f"arquivo não encontrado: {recurso.name}") from e
    linhas: list[Any] = []
    for numero, bruta in enumerate(texto.replace("\r\n", "\n").split("\n"), start=1):
        bruta = bruta.strip()
        if not bruta:
            continue
        try:
            linhas.append(json.loads(bruta))
        except json.JSONDecodeError as e:
            raise ErroDaSuite(f"JSON inválido na linha {numero} de '{recurso.name}': {e}") from e
    return linhas
