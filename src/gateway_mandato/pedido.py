"""Pedido de pagamento: o que o agente envia ao gateway, assinado com a chave dele.

A cadeia de confiança é: a pessoa assina o mandato, e o mandato declara a chave pública do
agente. Assim o gateway sabe que o pedido veio do agente que a pessoa autorizou, sem precisar
de um cadastro separado de agentes. Essa é a ideia central do Know Your Agent: saber quem é o
agente, quem o mandou e o que ele pode fazer.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from gateway_mandato.cripto import ParDeChaves, canonico, verificar_assinatura
from gateway_mandato.mandato import Categoria, MomentoComFuso, Reais


class PedidoDePagamento(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=8, max_length=64, description="Único por pedido; evita repetição")
    mandato_id: str = Field(min_length=1)
    tarefa_id: str = Field(min_length=1)
    agente_id: str = Field(min_length=1)
    chave_pix: str = Field(min_length=1, max_length=77)
    valor: Reais
    categoria_declarada: Categoria
    descricao: str = Field(default="", max_length=200)
    criado_em: MomentoComFuso

    def bytes_canonicos(self) -> bytes:
        return canonico(self.model_dump(mode="json"))

    def assinar(self, chaves_do_agente: ParDeChaves) -> PedidoAssinado:
        return PedidoAssinado(
            pedido=self, assinatura=chaves_do_agente.assinar(self.bytes_canonicos())
        )


class PedidoAssinado(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    pedido: PedidoDePagamento
    assinatura: str

    def assinatura_valida(self, chave_do_agente: str) -> bool:
        return verificar_assinatura(chave_do_agente, self.pedido.bytes_canonicos(), self.assinatura)
