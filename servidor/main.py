"""Ponto de entrada da função Python na Vercel: só a API pública da demo.

Coloca ``src/`` no caminho de importação, para funcionar mesmo que o pacote não seja
instalado no ambiente da função, e expõe ``app`` de ``gateway_mandato.publico``.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from gateway_mandato.publico import app  # noqa: E402

__all__ = ["app"]
