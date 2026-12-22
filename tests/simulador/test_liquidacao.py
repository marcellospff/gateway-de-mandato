"""Liquidação simulada: saldos, erros tipados, idempotência e comprovante."""

from __future__ import annotations

import re
from decimal import Decimal

import pytest

from gateway_mandato.mandato import Categoria
from gateway_mandato.pedido import PedidoDePagamento
from gateway_mandato.servico import Liquidante
from gateway_mandato.simulador import (
    ChaveInexistente,
    ConflitoDeIdempotencia,
    ContaInexistente,
    DiretorioSimulado,
    ErroDeLiquidacao,
    Liquidacao,
    LiquidanteSimulado,
    SaldoInsuficiente,
    ValorInvalido,
)

from .conftest import AGORA

PETFELIZ = "loja@petfeliz.com.br"


def test_transferencia_move_o_valor_exato(liquidacao: Liquidacao) -> None:
    comprovante = liquidacao.transferir("pf_marina", PETFELIZ, Decimal("139.90"), "ped_1")
    assert comprovante.valor == Decimal("139.90")
    assert comprovante.conta_origem == "pf_marina"
    assert comprovante.chave_destino == PETFELIZ
    assert comprovante.favorecido == "Pet Feliz"
    assert comprovante.id_idempotencia == "ped_1"
    assert comprovante.horario == AGORA
    assert liquidacao.saldo("pf_marina") == Decimal("360.10")
    assert liquidacao.saldo("pj_petfeliz") == Decimal("139.90")


def test_comprovante_tem_id_fim_a_fim_no_estilo_pix(liquidacao: Liquidacao) -> None:
    comprovante = liquidacao.transferir("pf_marina", PETFELIZ, Decimal("10"), "ped_2")
    assert re.fullmatch(r"E[0-9A-F]{31}", comprovante.id_fim_a_fim)


def test_id_fim_a_fim_e_deterministico(diretorio: DiretorioSimulado) -> None:
    a = Liquidacao(diretorio, {"pf_marina": Decimal("500")})
    b = Liquidacao(diretorio, {"pf_marina": Decimal("500")})
    c1 = a.transferir("pf_marina", PETFELIZ, Decimal("10"), "mesmo_pedido")
    c2 = b.transferir("pf_marina", PETFELIZ, Decimal("10"), "mesmo_pedido")
    assert c1.id_fim_a_fim == c2.id_fim_a_fim


def test_idempotencia_devolve_o_mesmo_comprovante_sem_debitar(
    liquidacao: Liquidacao,
) -> None:
    primeiro = liquidacao.transferir("pf_marina", PETFELIZ, Decimal("139.90"), "ped_3")
    segundo = liquidacao.transferir("pf_marina", PETFELIZ, Decimal("139.90"), "ped_3")
    assert segundo is primeiro
    assert liquidacao.saldo("pf_marina") == Decimal("360.10")
    assert liquidacao.saldo("pj_petfeliz") == Decimal("139.90")


@pytest.mark.parametrize(
    ("origem", "chave", "valor"),
    [
        ("pf_marina", PETFELIZ, "50.00"),  # valor diferente
        ("pf_marina", "vizinho@exemplo.com", "139.90"),  # destino diferente
        ("pf_vizinho", PETFELIZ, "139.90"),  # origem diferente
    ],
)
def test_id_com_dados_diferentes_e_conflito(
    liquidacao: Liquidacao, origem: str, chave: str, valor: str
) -> None:
    primeiro = liquidacao.transferir("pf_marina", PETFELIZ, Decimal("139.90"), "ped_3b")
    with pytest.raises(ConflitoDeIdempotencia, match="ped_3b"):
        liquidacao.transferir(origem, chave, Decimal(valor), "ped_3b")
    # O comprovante original continua valendo e nada novo foi debitado.
    assert liquidacao.transferir("pf_marina", PETFELIZ, Decimal("139.90"), "ped_3b") is primeiro
    assert liquidacao.saldo("pf_marina") == Decimal("360.10")
    assert liquidacao.saldo("pj_petfeliz") == Decimal("139.90")


def test_ids_diferentes_liquidam_de_novo(liquidacao: Liquidacao) -> None:
    liquidacao.transferir("pf_marina", PETFELIZ, Decimal("139.90"), "ped_4a")
    liquidacao.transferir("pf_marina", PETFELIZ, Decimal("139.90"), "ped_4b")
    assert liquidacao.saldo("pf_marina") == Decimal("220.20")
    assert liquidacao.saldo("pj_petfeliz") == Decimal("279.80")


def test_chave_inexistente(liquidacao: Liquidacao) -> None:
    with pytest.raises(ChaveInexistente, match="diretório"):
        liquidacao.transferir("pf_marina", "ninguem@exemplo.com", Decimal("10"), "ped_5")


def test_conta_de_origem_inexistente(liquidacao: Liquidacao) -> None:
    with pytest.raises(ContaInexistente, match="origem"):
        liquidacao.transferir("fantasma", PETFELIZ, Decimal("10"), "ped_6")
    with pytest.raises(ContaInexistente):
        liquidacao.saldo("fantasma")


def test_saldo_insuficiente_nao_debita_nada(liquidacao: Liquidacao) -> None:
    with pytest.raises(SaldoInsuficiente):
        liquidacao.transferir("pf_marina", PETFELIZ, Decimal("600.00"), "ped_7")
    assert liquidacao.saldo("pf_marina") == Decimal("500.00")
    assert liquidacao.saldo("pj_petfeliz") == Decimal("0")


@pytest.mark.parametrize("valor", ["0", "-5.00", "10.005"])
def test_valor_invalido(liquidacao: Liquidacao, valor: str) -> None:
    with pytest.raises(ValorInvalido):
        liquidacao.transferir("pf_marina", PETFELIZ, Decimal(valor), "ped_8")


def test_erros_sao_erros_de_liquidacao() -> None:
    for erro in (
        ChaveInexistente,
        ConflitoDeIdempotencia,
        ContaInexistente,
        SaldoInsuficiente,
        ValorInvalido,
    ):
        assert issubclass(erro, ErroDeLiquidacao)


def test_liquidante_simulado_satisfaz_o_protocolo(liquidacao: Liquidacao) -> None:
    liquidante: Liquidante = LiquidanteSimulado(liquidacao, "pf_marina")
    pedido = PedidoDePagamento(
        id="pedido_liq_01",
        mandato_id="mdt_x",
        tarefa_id="trf_x",
        agente_id="agente_x",
        chave_pix=PETFELIZ,
        valor=Decimal("139.90"),
        categoria_declarada=Categoria.PET,
        criado_em=AGORA,
    )
    comprovante = liquidante.liquidar(pedido)
    assert re.fullmatch(r"E[0-9A-F]{31}", comprovante)
    assert liquidacao.saldo("pj_petfeliz") == Decimal("139.90")

    # O id do pedido é a chave de idempotência: liquidar de novo não debita.
    assert liquidante.liquidar(pedido) == comprovante
    assert liquidacao.saldo("pf_marina") == Decimal("360.10")
