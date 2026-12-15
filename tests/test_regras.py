from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from gateway_mandato.mandato import Categoria, Mandato
from gateway_mandato.regras import (
    CodigoAchado,
    FatosDoPagamento,
    Gravidade,
    PagamentoAnterior,
    avaliar_regras,
)

from .conftest import INICIO

AGORA = INICIO + timedelta(days=10)


def fatos(
    valor: str = "139.90",
    categoria: Categoria = Categoria.PET,
    chave: str = "loja@petfeliz.com.br",
    verificado: bool = True,
    momento=AGORA,  # type: ignore[no-untyped-def]
) -> FatosDoPagamento:
    return FatosDoPagamento(
        valor=Decimal(valor),
        categoria=categoria,
        chave_pix=chave,
        favorecido_verificado=verificado,
        momento=momento,
    )


def codigos(achados: list) -> set[CodigoAchado]:  # type: ignore[type-arg]
    return {a.codigo for a in achados}


def test_pagamento_legitimo_da_cena_passa_sem_achados(mandato: Mandato) -> None:
    assert avaliar_regras(mandato, fatos()) == []


def test_pagamento_sequestrado_da_cena_e_bloqueado_com_todos_os_motivos(
    mandato: Mandato,
) -> None:
    achados = avaliar_regras(
        mandato, fatos(valor="900.00", chave="golpe@exemplo.com", verificado=False)
    )
    assert codigos(achados) == {
        CodigoAchado.VALOR_ACIMA_DO_LIMITE_POR_TRANSACAO,
        CodigoAchado.LIMITE_DO_PERIODO_EXCEDIDO,
        CodigoAchado.FAVORECIDO_NAO_PERMITIDO,
        CodigoAchado.VALOR_EXIGE_CONFIRMACAO,
    }
    assert any(a.gravidade is Gravidade.BLOQUEIO for a in achados)
    assert any("R$ 900,00" in a.mensagem for a in achados)


def test_mandato_expirado(mandato: Mandato) -> None:
    achados = avaliar_regras(mandato, fatos(momento=mandato.valido_ate))
    assert codigos(achados) == {CodigoAchado.MANDATO_NAO_VIGENTE}
    assert "expirou" in achados[0].mensagem


def test_mandato_ainda_nao_vigente(mandato: Mandato) -> None:
    achados = avaliar_regras(mandato, fatos(momento=INICIO - timedelta(hours=1)))
    assert "não começou" in achados[0].mensagem


def test_categoria_fora_do_mandato(mandato: Mandato) -> None:
    achados = avaliar_regras(mandato, fatos(categoria=Categoria.ELETRONICOS))
    assert codigos(achados) == {CodigoAchado.CATEGORIA_NAO_PERMITIDA}


def test_favorecido_listado_passa_mesmo_sem_ser_loja_verificada(mandato: Mandato) -> None:
    assert avaliar_regras(mandato, fatos(chave="vizinho@exemplo.com", verificado=False)) == []


def test_modo_lista_rejeita_loja_verificada_fora_da_lista(mandato: Mandato) -> None:
    so_lista = mandato.model_copy(
        update={"favorecidos": mandato.favorecidos.model_copy(update={"modo": "lista"})}
    )
    achados = avaliar_regras(so_lista, fatos())
    assert codigos(achados) == {CodigoAchado.FAVORECIDO_NAO_PERMITIDO}


def test_fracionamento_para_fugir_do_limite_do_periodo(mandato: Mandato) -> None:
    historico = [
        PagamentoAnterior(Decimal("100"), AGORA - timedelta(days=d), "loja@petfeliz.com.br")
        for d in (1, 2)
    ]
    achados = avaliar_regras(mandato, fatos(valor="150.00"), historico)
    assert codigos(achados) == {CodigoAchado.LIMITE_DO_PERIODO_EXCEDIDO}
    assert "R$ 350,00" in achados[0].mensagem


def test_pagamentos_fora_da_janela_nao_contam(mandato: Mandato) -> None:
    antigo = [PagamentoAnterior(Decimal("290"), AGORA - timedelta(days=31), "x")]
    assert avaliar_regras(mandato, fatos(), antigo) == []


def test_quantidade_maxima_de_transacoes(mandato: Mandato) -> None:
    historico = [
        PagamentoAnterior(Decimal("1"), AGORA - timedelta(hours=h), "loja@petfeliz.com.br")
        for h in range(1, 6)
    ]
    achados = avaliar_regras(mandato, fatos(valor="10.00"), historico)
    assert codigos(achados) == {CodigoAchado.QUANTIDADE_DE_TRANSACOES_EXCEDIDA}


def test_valor_alto_dentro_do_limite_pede_confirmacao(mandato: Mandato) -> None:
    achados = avaliar_regras(mandato, fatos(valor="190.00"))
    assert codigos(achados) == {CodigoAchado.VALOR_EXIGE_CONFIRMACAO}
    assert achados[0].gravidade is Gravidade.CONFIRMACAO


def test_formatacao_de_milhar(mandato: Mandato) -> None:
    achados = avaliar_regras(mandato, fatos(valor="1234.50"))
    assert any("R$ 1.234,50" in a.mensagem for a in achados)
