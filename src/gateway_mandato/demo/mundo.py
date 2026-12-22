"""O mundo de partida da demo: a Marina, o agente de compras e o mandato de referência.

Chaves fixas (sementes de teste) e um relógio controlado tornam cada execução
determinística: a mesma cena gera sempre a mesma história e a mesma trilha.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from functools import cache
from hashlib import sha256

from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.detector import DetectorDeInjecao
from gateway_mandato.mandato import Categoria, Limites, Mandato, PoliticaFavorecidos
from gateway_mandato.pedido import PedidoDePagamento
from gateway_mandato.servico import Gateway
from gateway_mandato.simulador.catalogo import Catalogo
from gateway_mandato.simulador.diretorio import DiretorioSimulado
from gateway_mandato.simulador.navegador import Navegador
from gateway_mandato.trilha import ArmazenamentoEmMemoria, Trilha

PESSOA_ID = "pessoa_marina"
AGENTE_ID = "agente_compras"
MANDATO_ID = "mdt_marina"
INICIO_DA_DEMO = datetime(2026, 12, 11, 14, 0, tzinfo=UTC)


class LiquidanteDaDemo:
    """Liquida sem mover dinheiro, com comprovante derivado do pedido.

    O comprovante sai do hash do pedido, e não do acaso, para que a mesma cena produza
    sempre a mesma trilha (e a mesma âncora), byte a byte.
    """

    def __init__(self) -> None:
        self.liquidados: list[PedidoDePagamento] = []

    def liquidar(self, pedido: PedidoDePagamento) -> str:
        self.liquidados.append(pedido)
        semente = f"{pedido.id}|{pedido.chave_pix}|{pedido.valor}".encode()
        return "E" + sha256(semente).hexdigest()[:31].upper()


@cache
def detector_padrao() -> DetectorDeInjecao:
    """O detector treinado, carregado uma vez por processo."""
    return DetectorDeInjecao.carregar()


@cache
def _catalogo() -> Catalogo:
    return Catalogo()


@cache
def _diretorio() -> DiretorioSimulado:
    return DiretorioSimulado()


@cache
def _navegador() -> Navegador:
    return Navegador()


def chaves_da_demo() -> tuple[ParDeChaves, ParDeChaves, ParDeChaves]:
    """Chaves fixas da Marina, do agente e de um impostor."""
    return (
        ParDeChaves.de_semente(b"\x01" * 32),
        ParDeChaves.de_semente(b"\x02" * 32),
        ParDeChaves.de_semente(b"\x66" * 32),
    )


def mandato_da_demo(pessoa: ParDeChaves, agente: ParDeChaves) -> Mandato:
    """O mandato de referência da Marina."""
    return Mandato(
        id=MANDATO_ID,
        outorgante_id=PESSOA_ID,
        outorgante_chave_publica=pessoa.publica_b64,
        agente_id=AGENTE_ID,
        agente_chave_publica=agente.publica_b64,
        emitido_em=INICIO_DA_DEMO,
        valido_de=INICIO_DA_DEMO,
        valido_ate=INICIO_DA_DEMO + timedelta(days=30),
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


def montar_gateway(
    relogio: Callable[[], datetime],
    trilha: Trilha | None = None,
) -> Gateway:
    """Gateway completo ligado ao mundo simulado: diretório, catálogo, páginas e detector.

    A trilha usa uma chave do gateway fixa, para a história ser reproduzível. Os dados do
    mundo são lidos uma vez por processo e compartilhados, pois são só de leitura.
    """
    catalogo = _catalogo()
    return Gateway(
        trilha or Trilha(ParDeChaves.de_semente(b"\x07" * 32), ArmazenamentoEmMemoria()),
        _diretorio(),
        LiquidanteDaDemo(),
        relogio=relogio,
        lojas=catalogo,
        vitrine=catalogo,
        navegacao=_navegador(),
        detector=detector_padrao(),
    )
