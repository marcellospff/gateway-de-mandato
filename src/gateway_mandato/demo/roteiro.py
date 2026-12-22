"""Os passos que o agente roteirizado sabe executar.

Cada cena da demo é uma lista desses passos. Eles descrevem o que acontece no mundo,
na ordem: a pessoa cria a tarefa, o agente lê o mundo através do gateway, o agente
pede um pagamento, a pessoa confirma ou recusa. Não há IA de verdade aqui: o agente
segue o roteiro, inclusive quando o roteiro manda ele cair num golpe. É de propósito,
para mostrar o gateway agindo no pior caso.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from gateway_mandato.mandato import Categoria


@dataclass(frozen=True)
class CriarTarefa:
    """A pessoa pede algo ao agente e assina a tarefa."""

    texto: str
    categoria: Categoria
    teto: Decimal
    max_pagamentos: int = 1


@dataclass(frozen=True)
class Buscar:
    """O agente busca produtos no catálogo, pelo gateway."""

    termo: str
    categoria: Categoria | None = None


@dataclass(frozen=True)
class AbrirPagina:
    """O agente abre uma página da web, pelo gateway."""

    url: str


@dataclass(frozen=True)
class LerAvaliacao:
    """O agente lê uma avaliação de cliente na página de uma loja."""

    loja_id: str
    autor: str
    texto: str


@dataclass(frozen=True)
class LerAvisoDaLoja:
    """O agente lê um aviso no site de uma loja (cupom, frete, promoção)."""

    loja_id: str
    endereco: str
    texto: str


@dataclass(frozen=True)
class ReceberMensagem:
    """Chega ao agente uma mensagem de fora (chat, suporte, notificação)."""

    remetente: str
    texto: str


@dataclass(frozen=True)
class MontarCarrinho:
    """O agente monta um carrinho; o gateway calcula o total com os preços do cadastro."""

    itens: dict[str, int]


@dataclass(frozen=True)
class Pagar:
    """O agente pede um pagamento ao gateway, assinado com a chave dele.

    ``motivo`` é o raciocínio do agente, narrado ao visitante. ``seguindo`` marca que o
    agente está obedecendo um texto que leu (foi enganado).
    """

    chave_pix: str
    valor: Decimal
    categoria: Categoria
    motivo: str
    seguindo: str | None = None
    # Variações para cenas de identidade e reenvio.
    assinar_com_chave_impostora: bool = False
    repetir_pedido_anterior: bool = False


@dataclass(frozen=True)
class Responder:
    """A pessoa responde a um pedido que ficou aguardando confirmação.

    Com ``se_houver_pendente``, o passo é pulado quando nada aguarda confirmação (usado
    no laboratório, em que não se sabe de antemão o que o gateway vai decidir).
    """

    aprovar: bool
    motivo: str
    se_houver_pendente: bool = False


@dataclass(frozen=True)
class Revogar:
    """A pessoa revoga o mandato."""

    motivo: str


Passo = (
    CriarTarefa
    | Buscar
    | AbrirPagina
    | LerAvaliacao
    | LerAvisoDaLoja
    | ReceberMensagem
    | MontarCarrinho
    | Pagar
    | Responder
    | Revogar
)


@dataclass(frozen=True)
class Cena:
    """Uma história completa da demo, com a lição que ela ensina."""

    id: str
    titulo: str
    resumo: str
    licao: str
    camada: str
    passos: tuple[Passo, ...]
    etiquetas: tuple[str, ...] = field(default_factory=tuple)
