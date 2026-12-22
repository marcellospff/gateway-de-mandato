"""Integração do simulador com o gateway.

``LiquidanteSimulado`` satisfaz o protocolo ``gateway_mandato.servico.Liquidante``:
quando o gateway aprova um pedido ele chama ``liquidar``, e a transferência acontece
de verdade no mundo simulado. O ``id`` do pedido vira a chave de idempotência.
"""

from __future__ import annotations

from gateway_mandato.pedido import PedidoDePagamento
from gateway_mandato.simulador.liquidacao import Liquidacao


class LiquidanteSimulado:
    """Liga o gateway à ``Liquidacao``: paga a partir de uma conta fixa de origem."""

    def __init__(self, liquidacao: Liquidacao, conta_origem: str) -> None:
        self._liquidacao = liquidacao
        self._conta_origem = conta_origem

    def liquidar(self, pedido: PedidoDePagamento) -> str:
        """Transfere o valor do pedido e devolve o identificador do comprovante."""
        comprovante = self._liquidacao.transferir(
            origem=self._conta_origem,
            chave_destino=pedido.chave_pix,
            valor=pedido.valor,
            id_idempotencia=pedido.id,
        )
        return comprovante.id_fim_a_fim
