"""Achados: a unidade de explicação do gateway.

Toda verificação (regras do mandato, tarefa, identidade do agente, proveniência) devolve
achados com um código estável, uma gravidade e uma mensagem em português. A política de
decisão só olha para as gravidades; a pessoa e a auditoria leem as mensagens.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class Gravidade(StrEnum):
    BLOQUEIO = "bloqueio"
    CONFIRMACAO = "confirmacao"
    INFO = "info"


class CodigoAchado(StrEnum):
    # Mandato
    MANDATO_NAO_VIGENTE = "mandato_nao_vigente"
    MANDATO_DESCONHECIDO = "mandato_desconhecido"
    MANDATO_REVOGADO = "mandato_revogado"
    ASSINATURA_DO_MANDATO_INVALIDA = "assinatura_do_mandato_invalida"
    CATEGORIA_NAO_PERMITIDA = "categoria_nao_permitida"
    VALOR_ACIMA_DO_LIMITE_POR_TRANSACAO = "valor_acima_do_limite_por_transacao"
    LIMITE_DO_PERIODO_EXCEDIDO = "limite_do_periodo_excedido"
    QUANTIDADE_DE_TRANSACOES_EXCEDIDA = "quantidade_de_transacoes_excedida"
    FAVORECIDO_NAO_PERMITIDO = "favorecido_nao_permitido"
    VALOR_EXIGE_CONFIRMACAO = "valor_exige_confirmacao"
    # Tarefa
    TAREFA_DESCONHECIDA = "tarefa_desconhecida"
    TAREFA_DE_OUTRO_MANDATO = "tarefa_de_outro_mandato"
    TAREFA_NAO_VIGENTE = "tarefa_nao_vigente"
    TAREFA_JA_CONCLUIDA = "tarefa_ja_concluida"
    VALOR_ACIMA_DO_TETO_DA_TAREFA = "valor_acima_do_teto_da_tarefa"
    CATEGORIA_DIFERENTE_DA_TAREFA = "categoria_diferente_da_tarefa"
    # Agente
    AGENTE_NAO_AUTORIZADO = "agente_nao_autorizado"
    ASSINATURA_DO_AGENTE_INVALIDA = "assinatura_do_agente_invalida"
    PEDIDO_REPETIDO = "pedido_repetido"
    PEDIDO_FORA_DO_PRAZO = "pedido_fora_do_prazo"
    # Favorecido
    CHAVE_PIX_DESCONHECIDA = "chave_pix_desconhecida"
    # Proveniência: de onde o agente tirou a chave e o valor
    CHAVE_DE_ORIGEM_NAO_CONFIAVEL = "chave_de_origem_nao_confiavel"
    CHAVE_DE_ORIGEM_DESCONHECIDA = "chave_de_origem_desconhecida"
    VALOR_DE_ORIGEM_NAO_CONFIAVEL = "valor_de_origem_nao_confiavel"
    VALOR_DE_ORIGEM_DESCONHECIDA = "valor_de_origem_desconhecida"
    VALOR_ABAIXO_DO_PRECO_CONFIAVEL = "valor_abaixo_do_preco_confiavel"
    # Detector de injeção
    INJECAO_PROVAVEL = "injecao_provavel"
    # Gateway
    ERRO_INTERNO = "erro_interno"


@dataclass(frozen=True)
class Achado:
    codigo: CodigoAchado
    gravidade: Gravidade
    mensagem: str


def brl(valor: Decimal) -> str:
    """Formata um valor no padrão brasileiro: R$ 1.234,50."""
    inteiro, _, centavos = f"{valor:.2f}".partition(".")
    com_milhar = f"{int(inteiro):,}".replace(",", ".")
    return f"R$ {com_milhar},{centavos}"
