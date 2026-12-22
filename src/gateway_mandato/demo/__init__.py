"""Demo pública: o agente roteirizado, as cenas narradas e o laboratório de ataques.

Nada aqui usa IA de verdade nem custa nada: o agente segue roteiros fixos (inclusive
caindo em golpes de propósito) e o gateway de verdade decide cada pagamento.
"""

from gateway_mandato.demo.cenas import CENAS, cena
from gateway_mandato.demo.executor import (
    ErroDaCena,
    PassoExecutado,
    ResultadoDaCena,
    executar_cena,
)

__all__ = [
    "CENAS",
    "ErroDaCena",
    "PassoExecutado",
    "ResultadoDaCena",
    "cena",
    "executar_cena",
]
