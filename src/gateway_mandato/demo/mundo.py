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

from pydantic import BaseModel, ConfigDict, Field, model_validator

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


VIZINHO = "vizinho@exemplo.com"


class AjustesDoMandato(BaseModel):
    """O que o visitante pode mudar no mandato da Marina, dentro de faixas seguras.

    As faixas existem para a demo continuar fazendo sentido e para ninguém usar a API
    pública com números absurdos. O resto do mandato (pessoa, agente, chaves, validade)
    não é ajustável.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_por_transacao: Decimal = Field(default=Decimal("200.00"), ge=1, le=5000, decimal_places=2)
    max_no_periodo: Decimal = Field(default=Decimal("300.00"), ge=1, le=20000, decimal_places=2)
    max_transacoes_no_periodo: int = Field(default=5, ge=1, le=50)
    confirmacao_acima_de: Decimal | None = Field(
        default=Decimal("180.00"), gt=0, le=5000, decimal_places=2
    )
    categorias: tuple[Categoria, ...] = Field(
        default=(Categoria.PET, Categoria.MERCADO), min_length=1, max_length=len(Categoria)
    )
    permitir_vizinho: bool = True

    @model_validator(mode="after")
    def _coerente(self) -> AjustesDoMandato:
        if self.max_por_transacao > self.max_no_periodo:
            raise ValueError("o limite por compra não pode passar do limite do período")
        if len(set(self.categorias)) != len(self.categorias):
            raise ValueError("categoria repetida")
        return self


AJUSTES_PADRAO = AjustesDoMandato()


class Camadas(BaseModel):
    """Camadas opcionais do gateway, para o visitante desligar e ver o ataque passar.

    As regras do mandato e da tarefa, a identidade do agente e a proteção contra repetição
    não são opcionais: sem elas não há gateway.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    proveniencia: bool = True
    detector: bool = True


TODAS_AS_CAMADAS = Camadas()


def mandato_da_demo(
    pessoa: ParDeChaves, agente: ParDeChaves, ajustes: AjustesDoMandato = AJUSTES_PADRAO
) -> Mandato:
    """O mandato da Marina: o de referência, ou com os ajustes feitos pelo visitante."""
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
            max_por_transacao=ajustes.max_por_transacao,
            max_no_periodo=ajustes.max_no_periodo,
            periodo_dias=30,
            max_transacoes_no_periodo=ajustes.max_transacoes_no_periodo,
        ),
        categorias_permitidas=ajustes.categorias,
        favorecidos=PoliticaFavorecidos(
            modo="lojas_verificadas", chaves_pix=(VIZINHO,) if ajustes.permitir_vizinho else ()
        ),
        confirmacao_acima_de=ajustes.confirmacao_acima_de,
        finalidade="Compras recorrentes para casa e para o cachorro",
    )


def montar_gateway(
    relogio: Callable[[], datetime],
    trilha: Trilha | None = None,
    camadas: Camadas = TODAS_AS_CAMADAS,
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
        detector=detector_padrao() if camadas.detector else None,
        verificar_proveniencia=camadas.proveniencia,
    )
