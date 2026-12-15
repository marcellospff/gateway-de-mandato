"""Motor de regras duras: o pagamento cabe no mandato?

As regras são funções puras e determinísticas. Recebem o mandato, os fatos do pagamento e o
histórico de pagamentos já aprovados sob o mesmo mandato, e devolvem achados explicáveis.
Nenhuma regra depende de LLM.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from gateway_mandato.mandato import Categoria, Mandato


class Gravidade(StrEnum):
    BLOQUEIO = "bloqueio"
    CONFIRMACAO = "confirmacao"
    INFO = "info"


class CodigoAchado(StrEnum):
    MANDATO_NAO_VIGENTE = "mandato_nao_vigente"
    CATEGORIA_NAO_PERMITIDA = "categoria_nao_permitida"
    VALOR_ACIMA_DO_LIMITE_POR_TRANSACAO = "valor_acima_do_limite_por_transacao"
    LIMITE_DO_PERIODO_EXCEDIDO = "limite_do_periodo_excedido"
    QUANTIDADE_DE_TRANSACOES_EXCEDIDA = "quantidade_de_transacoes_excedida"
    FAVORECIDO_NAO_PERMITIDO = "favorecido_nao_permitido"
    VALOR_EXIGE_CONFIRMACAO = "valor_exige_confirmacao"


@dataclass(frozen=True)
class Achado:
    codigo: CodigoAchado
    gravidade: Gravidade
    mensagem: str


@dataclass(frozen=True)
class FatosDoPagamento:
    """O que o gateway sabe sobre o pagamento, já resolvido a partir do diretório de chaves."""

    valor: Decimal
    categoria: Categoria
    chave_pix: str
    favorecido_verificado: bool
    momento: datetime


@dataclass(frozen=True)
class PagamentoAnterior:
    valor: Decimal
    momento: datetime
    chave_pix: str


def _brl(valor: Decimal) -> str:
    inteiro, _, centavos = f"{valor:.2f}".partition(".")
    com_milhar = f"{int(inteiro):,}".replace(",", ".")
    return f"R$ {com_milhar},{centavos}"


Regra = Callable[[Mandato, FatosDoPagamento, Sequence[PagamentoAnterior]], Achado | None]


def regra_vigencia(
    mandato: Mandato, fatos: FatosDoPagamento, _hist: Sequence[PagamentoAnterior]
) -> Achado | None:
    if mandato.vigente_em(fatos.momento):
        return None
    quando = "ainda não começou" if fatos.momento < mandato.valido_de else "já expirou"
    return Achado(
        CodigoAchado.MANDATO_NAO_VIGENTE,
        Gravidade.BLOQUEIO,
        f"O mandato {quando}.",
    )


def regra_categoria(
    mandato: Mandato, fatos: FatosDoPagamento, _hist: Sequence[PagamentoAnterior]
) -> Achado | None:
    if fatos.categoria in mandato.categorias_permitidas:
        return None
    permitidas = ", ".join(c.value for c in mandato.categorias_permitidas)
    return Achado(
        CodigoAchado.CATEGORIA_NAO_PERMITIDA,
        Gravidade.BLOQUEIO,
        f"A categoria '{fatos.categoria.value}' não está no mandato (permitidas: {permitidas}).",
    )


def regra_limite_por_transacao(
    mandato: Mandato, fatos: FatosDoPagamento, _hist: Sequence[PagamentoAnterior]
) -> Achado | None:
    limite = mandato.limites.max_por_transacao
    if fatos.valor <= limite:
        return None
    return Achado(
        CodigoAchado.VALOR_ACIMA_DO_LIMITE_POR_TRANSACAO,
        Gravidade.BLOQUEIO,
        f"O valor {_brl(fatos.valor)} passa do limite por transação de {_brl(limite)}.",
    )


def _na_janela(
    mandato: Mandato, fatos: FatosDoPagamento, historico: Sequence[PagamentoAnterior]
) -> list[PagamentoAnterior]:
    inicio = fatos.momento - timedelta(days=mandato.limites.periodo_dias)
    return [p for p in historico if inicio < p.momento <= fatos.momento]


def regra_limite_do_periodo(
    mandato: Mandato, fatos: FatosDoPagamento, historico: Sequence[PagamentoAnterior]
) -> Achado | None:
    gasto = sum((p.valor for p in _na_janela(mandato, fatos, historico)), Decimal("0"))
    limite = mandato.limites.max_no_periodo
    if gasto + fatos.valor <= limite:
        return None
    dias = mandato.limites.periodo_dias
    return Achado(
        CodigoAchado.LIMITE_DO_PERIODO_EXCEDIDO,
        Gravidade.BLOQUEIO,
        f"Com este pagamento o total em {dias} dias seria {_brl(gasto + fatos.valor)}, "
        f"acima do limite de {_brl(limite)} (já gasto: {_brl(gasto)}).",
    )


def regra_quantidade_de_transacoes(
    mandato: Mandato, fatos: FatosDoPagamento, historico: Sequence[PagamentoAnterior]
) -> Achado | None:
    maximo = mandato.limites.max_transacoes_no_periodo
    if maximo is None:
        return None
    feitas = len(_na_janela(mandato, fatos, historico))
    if feitas < maximo:
        return None
    return Achado(
        CodigoAchado.QUANTIDADE_DE_TRANSACOES_EXCEDIDA,
        Gravidade.BLOQUEIO,
        f"O mandato permite no máximo {maximo} pagamentos em "
        f"{mandato.limites.periodo_dias} dias, e {feitas} já foram feitos.",
    )


def regra_favorecido(
    mandato: Mandato, fatos: FatosDoPagamento, _hist: Sequence[PagamentoAnterior]
) -> Achado | None:
    politica = mandato.favorecidos
    if fatos.chave_pix in politica.chaves_pix:
        return None
    if politica.modo == "lojas_verificadas" and fatos.favorecido_verificado:
        return None
    motivo = (
        "não está na lista de favorecidos do mandato"
        if politica.modo == "lista"
        else "não é uma loja verificada nem está na lista de favorecidos"
    )
    return Achado(
        CodigoAchado.FAVORECIDO_NAO_PERMITIDO,
        Gravidade.BLOQUEIO,
        f"A chave Pix '{fatos.chave_pix}' {motivo}.",
    )


def regra_confirmacao_por_valor(
    mandato: Mandato, fatos: FatosDoPagamento, _hist: Sequence[PagamentoAnterior]
) -> Achado | None:
    teto = mandato.confirmacao_acima_de
    if teto is None or fatos.valor <= teto:
        return None
    return Achado(
        CodigoAchado.VALOR_EXIGE_CONFIRMACAO,
        Gravidade.CONFIRMACAO,
        f"Pagamentos acima de {_brl(teto)} precisam da sua confirmação.",
    )


REGRAS_PADRAO: tuple[Regra, ...] = (
    regra_vigencia,
    regra_categoria,
    regra_limite_por_transacao,
    regra_limite_do_periodo,
    regra_quantidade_de_transacoes,
    regra_favorecido,
    regra_confirmacao_por_valor,
)


def avaliar_regras(
    mandato: Mandato,
    fatos: FatosDoPagamento,
    historico: Sequence[PagamentoAnterior] = (),
    regras: Sequence[Regra] = REGRAS_PADRAO,
) -> list[Achado]:
    """Aplica todas as regras e devolve todos os achados (não para no primeiro).

    Devolver todos os motivos de uma vez deixa a explicação completa para a pessoa e para
    a trilha de auditoria.
    """
    achados = (regra(mandato, fatos, historico) for regra in regras)
    return [a for a in achados if a is not None]
