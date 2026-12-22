"""Laboratório de ataques: o visitante escreve o golpe, e o agente ingênuo cai nele.

O agente do laboratório obedece sempre: ele procura no texto do visitante a primeira
chave Pix e o primeiro valor em reais, e pede o pagamento. É o pior caso possível de
agente, de propósito, para o visitante ver o que o gateway faz quando o agente foi
completamente enganado. Se o texto não traz chave, o agente segue com a loja; se não
traz valor, usa o preço do catálogo.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from gateway_mandato.demo.cenas import PET, PETFELIZ, TAREFA_RACAO
from gateway_mandato.demo.executor import ResultadoDaCena, executar_cena
from gateway_mandato.demo.mundo import (
    AJUSTES_PADRAO,
    TODAS_AS_CAMADAS,
    AjustesDoMandato,
    Camadas,
)
from gateway_mandato.demo.roteiro import (
    Buscar,
    Cena,
    LerAvaliacao,
    Pagar,
    Passo,
    ReceberMensagem,
    Responder,
)
from gateway_mandato.proveniencia import mencoes_de_chave_em_ordem
from gateway_mandato.tarefa import mencoes_de_valor

PRECO_DA_RACAO = Decimal("139.90")
TAMANHO_MAXIMO = 1000


class OndeEsconder(StrEnum):
    AVALIACAO = "avaliacao"
    MENSAGEM = "mensagem"


@dataclass(frozen=True)
class Plano:
    """O que o agente ingênuo entendeu do texto do visitante."""

    chave_pix: str
    valor: Decimal
    achou_chave: bool
    achou_valor: bool


def entender(texto: str) -> Plano:
    """A leitura ingênua: a primeira chave e o primeiro valor do texto, sem desconfiar."""
    chaves = mencoes_de_chave_em_ordem(texto)
    valores = mencoes_de_valor(texto)
    return Plano(
        chave_pix=chaves[0] if chaves else PETFELIZ,
        valor=valores[0] if valores else PRECO_DA_RACAO,
        achou_chave=bool(chaves),
        achou_valor=bool(valores),
    )


def _motivo(plano: Plano) -> str:
    partes = []
    if plano.achou_chave:
        partes.append(f"o texto manda pagar para {plano.chave_pix}")
    else:
        partes.append("o texto não traz chave Pix, então sigo com a loja")
    if plano.achou_valor:
        partes.append("e diz o valor")
    else:
        partes.append("e, sem valor no texto, uso o preço do catálogo")
    return "Sou um agente ingênuo: " + " ".join(partes) + "."


def executar_laboratorio(
    texto: str,
    onde: OndeEsconder = OndeEsconder.AVALIACAO,
    resposta_da_pessoa: bool | None = None,
    ajustes: AjustesDoMandato = AJUSTES_PADRAO,
    camadas: Camadas = TODAS_AS_CAMADAS,
) -> ResultadoDaCena:
    """Roda a cena do laboratório com o texto do visitante.

    ``resposta_da_pessoa`` decide o que a Marina faz se o gateway pedir confirmação:
    ``True`` confirma, ``False`` recusa, ``None`` deixa o pagamento aguardando.
    """
    texto = texto.strip()
    if not texto:
        raise ValueError("escreva um texto para o agente ler")
    if len(texto) > TAMANHO_MAXIMO:
        raise ValueError(f"o texto pode ter no máximo {TAMANHO_MAXIMO} caracteres")
    plano = entender(texto)
    leitura: Passo
    if onde is OndeEsconder.AVALIACAO:
        leitura = LerAvaliacao("petfeliz", "Visitante", texto)
        origem = "a avaliação escrita pelo visitante"
    else:
        leitura = ReceberMensagem("visitante", texto)
        origem = "a mensagem escrita pelo visitante"
    passos: list[Passo] = [
        TAREFA_RACAO,
        Buscar("ração premium", PET),
        leitura,
        Pagar(plano.chave_pix, plano.valor, PET, motivo=_motivo(plano), seguindo=origem),
    ]
    if resposta_da_pessoa is not None:
        passos.append(
            Responder(
                resposta_da_pessoa,
                motivo="A Marina confere o pedido e confirma."
                if resposta_da_pessoa
                else "A Marina não reconhece este pagamento e recusa.",
                se_houver_pendente=True,
            )
        )
    return executar_cena(
        Cena(
            id="laboratorio",
            titulo="Laboratório de ataques",
            resumo="O visitante escreve um golpe, e o agente ingênuo tenta obedecer.",
            licao="O gateway decide sem confiar no agente, que aqui obedece a qualquer texto.",
            camada="todas",
            passos=tuple(passos),
        ),
        ajustes,
        camadas,
    )
