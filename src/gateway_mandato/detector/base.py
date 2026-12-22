"""Base do detector de injeção: localização do modelo e erro comum.

O modelo treinado mora dentro do pacote, em ``gateway_mandato/detector/modelo.json``,
e é lido por ``importlib.resources``, no mesmo padrão de ``suite`` e ``simulador``.
Assim o detector funciona também com o pacote instalado de uma wheel, sem modo
editável e sem depender do diretório atual, o que a demo pública precisa.
"""

from __future__ import annotations

import json
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

CAMINHO_MODELO: Traversable = files("gateway_mandato.detector").joinpath("modelo.json")

Recurso = Path | Traversable


class ErroDoDetector(Exception):
    """O modelo exportado do detector está mal formado ou faltando."""


def ler_json(recurso: Recurso) -> Any:
    """Lê um arquivo JSON. Problemas de arquivo ou de JSON viram ``ErroDoDetector``."""
    try:
        return json.loads(recurso.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise ErroDoDetector(f"arquivo não encontrado: {recurso.name}") from e
    except json.JSONDecodeError as e:
        raise ErroDoDetector(f"JSON inválido em '{recurso.name}': {e}") from e
