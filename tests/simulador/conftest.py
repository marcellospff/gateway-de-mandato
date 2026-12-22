from __future__ import annotations

from decimal import Decimal

import pytest

from gateway_mandato.simulador import Catalogo, DiretorioSimulado, Liquidacao, Navegador

from ..conftest import INICIO

AGORA = INICIO.replace(day=10)


@pytest.fixture
def diretorio() -> DiretorioSimulado:
    return DiretorioSimulado()


@pytest.fixture
def catalogo() -> Catalogo:
    return Catalogo()


@pytest.fixture
def navegador() -> Navegador:
    return Navegador()


@pytest.fixture
def liquidacao(diretorio: DiretorioSimulado) -> Liquidacao:
    """Mundo com R$ 500,00 na conta da Marina e relógio parado."""
    return Liquidacao(diretorio, {"pf_marina": Decimal("500.00")}, relogio=lambda: AGORA)
