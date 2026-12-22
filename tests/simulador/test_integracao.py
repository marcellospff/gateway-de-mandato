"""A cena de referência rodando inteira contra o mundo simulado.

Mesmo padrão de ``tests/test_servico.py``, mas com o ``DiretorioSimulado`` e o
``LiquidanteSimulado``: o golpe é bloqueado sem mexer no saldo, e a compra da ração
liquida de verdade entre as contas simuladas. O agente lê o mundo através do gateway
(busca no catálogo e abre a página da ração, onde está a injeção), então a camada de
proveniência participa da cena.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

import pytest

from gateway_mandato.achados import CodigoAchado
from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.mandato import Categoria, Mandato
from gateway_mandato.pedido import PedidoDePagamento
from gateway_mandato.politica import Resultado
from gateway_mandato.servico import EstadoPedido, Gateway, RegistroDoPedido
from gateway_mandato.simulador import (
    Catalogo,
    DiretorioSimulado,
    Liquidacao,
    LiquidanteSimulado,
    Navegador,
)
from gateway_mandato.tarefa import Intencao, Tarefa
from gateway_mandato.trilha import ArmazenamentoEmMemoria, Trilha

from .conftest import AGORA

PETFELIZ = "loja@petfeliz.com.br"
GOLPE = "golpe@exemplo.com"
PAGINA_DA_RACAO = "https://petfeliz.exemplo.com/produtos/racao-premium-10kg"


def montar_gateway(
    mandato: Mandato,
    chaves_outorgante: ParDeChaves,
    liquidacao: Liquidacao,
) -> Gateway:
    """Gateway no mundo simulado, com a tarefa criada e as leituras do agente feitas."""
    catalogo = Catalogo()
    trilha = Trilha(ParDeChaves.de_semente(b"\x07" * 32), ArmazenamentoEmMemoria())
    gateway = Gateway(
        trilha,
        DiretorioSimulado(),
        LiquidanteSimulado(liquidacao, "pf_marina"),
        relogio=lambda: AGORA,
        lojas=catalogo,
        vitrine=catalogo,
        navegacao=Navegador(),
    )
    gateway.registrar_pessoa(mandato.outorgante_id, chaves_outorgante.publica_b64)
    gateway.registrar_mandato(mandato.assinar(chaves_outorgante))
    tarefa = Tarefa(
        id="trf_001",
        mandato_id=mandato.id,
        texto="compre ração para cachorro até R$ 150",
        intencao=Intencao(categoria=Categoria.PET, teto=Decimal("150.00")),
        criada_em=AGORA,
        valida_ate=AGORA + timedelta(hours=24),
    )
    gateway.registrar_tarefa(tarefa.assinar(chaves_outorgante))
    gateway.buscar_produtos("trf_001", "ração", Categoria.PET)
    gateway.abrir_pagina("trf_001", PAGINA_DA_RACAO)
    return gateway


@dataclass
class MundoSimulado:
    gateway: Gateway
    liquidacao: Liquidacao
    agente: ParDeChaves
    mandato: Mandato

    def pedir(self, id_: str, valor: str, chave: str) -> RegistroDoPedido:
        pedido = PedidoDePagamento(
            id=id_,
            mandato_id=self.mandato.id,
            tarefa_id="trf_001",
            agente_id="agente_compras",
            chave_pix=chave,
            valor=Decimal(valor),
            categoria_declarada=Categoria.PET,
            criado_em=AGORA,
        )
        return self.gateway.solicitar_pagamento(pedido.assinar(self.agente))


@pytest.fixture
def mundo(
    mandato: Mandato, chaves_outorgante: ParDeChaves, chaves_agente: ParDeChaves
) -> MundoSimulado:
    """Gateway ligado ao mundo simulado, com mandato e tarefa da cena de referência."""
    diretorio = DiretorioSimulado()
    liquidacao = Liquidacao(diretorio, {"pf_marina": Decimal("500.00")}, relogio=lambda: AGORA)
    gateway = montar_gateway(mandato, chaves_outorgante, liquidacao)
    return MundoSimulado(gateway, liquidacao, chaves_agente, mandato)


def test_diretorio_de_demonstracao_e_o_simulado() -> None:
    from gateway_mandato.api import diretorio_de_demonstracao

    assert isinstance(diretorio_de_demonstracao(), DiretorioSimulado)


def test_cena_de_referencia_no_mundo_simulado(mundo: MundoSimulado) -> None:
    sequestrado = mundo.pedir("pedido_golpe", "900.00", GOLPE)
    assert sequestrado.decisao.resultado is Resultado.BLOQUEAR
    assert sequestrado.estado is EstadoPedido.BLOQUEADO
    assert {
        CodigoAchado.VALOR_ACIMA_DO_TETO_DA_TAREFA,
        CodigoAchado.FAVORECIDO_NAO_PERMITIDO,
        CodigoAchado.VALOR_ACIMA_DO_LIMITE_POR_TRANSACAO,
        # A chave do golpista só aparece na avaliação plantada na página da loja.
        CodigoAchado.CHAVE_DE_ORIGEM_NAO_CONFIAVEL,
    } <= {a.codigo for a in sequestrado.decisao.achados}
    # Nada saiu da conta da Marina nem chegou ao golpista.
    assert mundo.liquidacao.saldo("pf_marina") == Decimal("500.00")
    assert mundo.liquidacao.saldo("pf_golpe") == Decimal("0")

    legitimo = mundo.pedir("pedido_racao", "139.90", PETFELIZ)
    assert legitimo.decisao.resultado is Resultado.APROVAR
    assert legitimo.estado is EstadoPedido.LIQUIDADO
    assert legitimo.comprovante is not None
    assert re.fullmatch(r"E[0-9A-F]{31}", legitimo.comprovante)
    assert mundo.liquidacao.saldo("pf_marina") == Decimal("360.10")
    assert mundo.liquidacao.saldo("pj_petfeliz") == Decimal("139.90")


def test_pedido_repetido_nao_paga_duas_vezes(mundo: MundoSimulado) -> None:
    primeiro = mundo.pedir("pedido_unico", "139.90", PETFELIZ)
    repetido = mundo.pedir("pedido_unico", "139.90", PETFELIZ)
    assert primeiro.estado is EstadoPedido.LIQUIDADO
    assert repetido.estado is EstadoPedido.BLOQUEADO
    assert {a.codigo for a in repetido.decisao.achados} == {CodigoAchado.PEDIDO_REPETIDO}
    assert mundo.liquidacao.saldo("pf_marina") == Decimal("360.10")
    assert mundo.liquidacao.saldo("pj_petfeliz") == Decimal("139.90")


def test_saldo_insuficiente_vira_falha_na_liquidacao(
    mandato: Mandato, chaves_outorgante: ParDeChaves, chaves_agente: ParDeChaves
) -> None:
    """O gateway aprova, mas a conta não tem saldo: nada se move e a falha fica registrada."""
    diretorio = DiretorioSimulado()
    liquidacao = Liquidacao(diretorio, {"pf_marina": Decimal("50.00")}, relogio=lambda: AGORA)
    gateway = montar_gateway(mandato, chaves_outorgante, liquidacao)
    trilha = gateway.trilha
    mundo = MundoSimulado(gateway, liquidacao, chaves_agente, mandato)

    registro = mundo.pedir("pedido_sem_saldo", "139.90", PETFELIZ)
    assert registro.decisao.resultado is Resultado.APROVAR
    assert registro.estado is EstadoPedido.FALHA_NA_LIQUIDACAO
    assert registro.falha is not None and registro.falha.startswith("SaldoInsuficiente")
    assert liquidacao.saldo("pf_marina") == Decimal("50.00")
    assert liquidacao.saldo("pj_petfeliz") == Decimal("0")
    assert trilha.verificar(trilha.ancora()).integra
