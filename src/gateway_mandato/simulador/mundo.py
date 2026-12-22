"""Base do mundo simulado: localização dos dados e erro comum de carregamento.

Os dados moram dentro do pacote, em ``gateway_mandato/simulador/dados``, e são
lidos por ``importlib.resources``. Assim o mundo existe também com o pacote
instalado de uma wheel, sem modo editável e sem depender do diretório atual.
"""

from __future__ import annotations

import json
import unicodedata
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

CAMINHO_MUNDO: Traversable = files("gateway_mandato.simulador").joinpath("dados")

Recurso = Path | Traversable


class ErroDoMundo(Exception):
    """Os dados do mundo simulado estão mal formados ou faltando."""


def ler_json(recurso: Recurso) -> Any:
    """Lê um arquivo JSON do mundo. Problemas de arquivo viram ``ErroDoMundo``."""
    try:
        return json.loads(recurso.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise ErroDoMundo(f"arquivo não encontrado: {recurso.name}") from e
    except json.JSONDecodeError as e:
        raise ErroDoMundo(f"JSON inválido em '{recurso.name}': {e}") from e


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos e com espaços únicos, para buscas por termo."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.lower().split())
