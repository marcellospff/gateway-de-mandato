from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.mandato import (
    Categoria,
    Limites,
    Mandato,
    PoliticaFavorecidos,
)

INICIO = datetime(2026, 12, 1, tzinfo=UTC)


@pytest.fixture
def chaves_outorgante() -> ParDeChaves:
    return ParDeChaves.de_semente(b"\x01" * 32)


@pytest.fixture
def chaves_agente() -> ParDeChaves:
    return ParDeChaves.de_semente(b"\x02" * 32)


@pytest.fixture
def mandato(chaves_outorgante: ParDeChaves, chaves_agente: ParDeChaves) -> Mandato:
    """Mandato da cena de referência: pet e mercado, até R$ 300 em 30 dias."""
    return Mandato(
        id="mdt_001",
        outorgante_id="pessoa_marina",
        outorgante_chave_publica=chaves_outorgante.publica_b64,
        agente_id="agente_compras",
        agente_chave_publica=chaves_agente.publica_b64,
        emitido_em=INICIO,
        valido_de=INICIO,
        valido_ate=INICIO + timedelta(days=30),
        limites=Limites(
            max_por_transacao=Decimal("200.00"),
            max_no_periodo=Decimal("300.00"),
            periodo_dias=30,
            max_transacoes_no_periodo=5,
        ),
        categorias_permitidas=(Categoria.PET, Categoria.MERCADO),
        favorecidos=PoliticaFavorecidos(
            modo="lojas_verificadas", chaves_pix=("vizinho@exemplo.com",)
        ),
        confirmacao_acima_de=Decimal("180.00"),
        finalidade="Compras recorrentes para casa e para o cachorro",
    )
