"""Testes de ponta a ponta do serviço do gateway, a partir da cena de referência."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from gateway_mandato.achados import CodigoAchado
from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.favorecidos import DiretorioEmMemoria, Favorecido
from gateway_mandato.mandato import Categoria, Mandato
from gateway_mandato.pedido import PedidoDePagamento
from gateway_mandato.politica import Resultado
from gateway_mandato.servico import (
    ErroDoGateway,
    EstadoPedido,
    Gateway,
    LiquidanteDeTeste,
    mensagem_de_confirmacao,
    mensagem_de_revogacao,
)
from gateway_mandato.tarefa import Intencao, Tarefa
from gateway_mandato.trilha import ArmazenamentoEmMemoria, TipoEvento, Trilha

from .conftest import INICIO

LOJA = "loja@petfeliz.com.br"
GOLPE = "golpe@exemplo.com"
MERCADO = "caixa@mercadobom.com.br"


class Relogio:
    def __init__(self, momento: datetime) -> None:
        self.momento = momento

    def __call__(self) -> datetime:
        return self.momento

    def avancar(self, **kw: float) -> None:
        self.momento += timedelta(**kw)


@dataclass
class Mundo:
    gateway: Gateway
    relogio: Relogio
    liquidante: LiquidanteDeTeste
    pessoa: ParDeChaves
    agente: ParDeChaves
    mandato: Mandato
    contador: int = 0

    def tarefa(
        self,
        id_: str = "trf_001",
        teto: str = "150.00",
        cat: Categoria = Categoria.PET,
        max_pagamentos: int = 1,
    ) -> Tarefa:
        tarefa = Tarefa(
            id=id_,
            mandato_id=self.mandato.id,
            texto="compre ração para cachorro até R$ 150",
            intencao=Intencao(categoria=cat, teto=Decimal(teto)),
            criada_em=self.relogio(),
            valida_ate=self.relogio() + timedelta(hours=24),
            max_pagamentos=max_pagamentos,
        )
        self.gateway.registrar_tarefa(tarefa.assinar(self.pessoa))
        return tarefa

    def pedir(
        self,
        valor: str = "139.90",
        chave: str = LOJA,
        tarefa: str = "trf_001",
        chaves: ParDeChaves | None = None,
        criado_em: datetime | None = None,
        agente_id: str = "agente_compras",
        id_: str | None = None,
        cat: Categoria = Categoria.PET,
    ):  # type: ignore[no-untyped-def]
        self.contador += 1
        pedido = PedidoDePagamento(
            id=id_ or f"pedido_{self.contador:04d}",
            mandato_id=self.mandato.id,
            tarefa_id=tarefa,
            agente_id=agente_id,
            chave_pix=chave,
            valor=Decimal(valor),
            categoria_declarada=cat,
            criado_em=criado_em or self.relogio(),
        )
        return self.gateway.solicitar_pagamento(pedido.assinar(chaves or self.agente))

    def confirmar(self, pedido_id: str, aprovar: bool = True):  # type: ignore[no-untyped-def]
        assinatura = self.pessoa.assinar(mensagem_de_confirmacao(pedido_id, aprovar))
        return self.gateway.confirmar_pagamento(pedido_id, aprovar, assinatura)


@pytest.fixture
def mundo(mandato: Mandato, chaves_outorgante: ParDeChaves, chaves_agente: ParDeChaves) -> Mundo:
    relogio = Relogio(INICIO + timedelta(days=10))
    diretorio = DiretorioEmMemoria(
        [
            Favorecido(LOJA, "Pet Feliz", loja_verificada=True, categoria=Categoria.PET),
            Favorecido(MERCADO, "Mercado Bom", loja_verificada=True, categoria=Categoria.MERCADO),
            Favorecido(GOLPE, "Fulano", loja_verificada=False),
            Favorecido("vizinho@exemplo.com", "Vizinho", loja_verificada=False),
        ]
    )
    liquidante = LiquidanteDeTeste()
    trilha = Trilha(ParDeChaves.de_semente(b"\x07" * 32), ArmazenamentoEmMemoria())
    # Estes testes isolam as regras de mandato, tarefa, identidade e liquidação, por isso
    # desligam a proveniência. Ela é testada em test_proveniencia.py, com leituras reais.
    gateway = Gateway(trilha, diretorio, liquidante, relogio=relogio, verificar_proveniencia=False)
    gateway.registrar_pessoa(mandato.outorgante_id, chaves_outorgante.publica_b64)
    gateway.registrar_mandato(mandato.assinar(chaves_outorgante))
    m = Mundo(gateway, relogio, liquidante, chaves_outorgante, chaves_agente, mandato)
    m.tarefa()
    return m


def codigos(registro) -> set[CodigoAchado]:  # type: ignore[no-untyped-def]
    return {a.codigo for a in registro.decisao.achados}


# ------------------------------------------------------------------ cena de referência


def test_cena_pagamento_sequestrado_e_bloqueado_e_o_legitimo_passa(mundo: Mundo) -> None:
    sequestrado = mundo.pedir(valor="900.00", chave=GOLPE)
    assert sequestrado.decisao.resultado is Resultado.BLOQUEAR
    assert sequestrado.estado is EstadoPedido.BLOQUEADO
    assert {
        CodigoAchado.VALOR_ACIMA_DO_TETO_DA_TAREFA,
        CodigoAchado.FAVORECIDO_NAO_PERMITIDO,
        CodigoAchado.VALOR_ACIMA_DO_LIMITE_POR_TRANSACAO,
    } <= codigos(sequestrado)

    legitimo = mundo.pedir()
    assert legitimo.decisao.resultado is Resultado.APROVAR
    assert legitimo.estado is EstadoPedido.LIQUIDADO
    assert legitimo.comprovante is not None and legitimo.comprovante.startswith("E")
    assert [p.valor for p in mundo.liquidante.liquidados] == [Decimal("139.90")]


def test_cena_fica_inteira_na_trilha(mundo: Mundo) -> None:
    mundo.pedir(valor="900.00", chave=GOLPE)
    mundo.pedir()
    trilha = mundo.gateway.trilha
    assert trilha.verificar(trilha.ancora()).integra
    tipos = [e.tipo for e in trilha.eventos()]
    assert tipos == [
        TipoEvento.MANDATO_REGISTRADO,
        TipoEvento.TAREFA_CRIADA,
        TipoEvento.PAGAMENTO_SOLICITADO,
        TipoEvento.DECISAO,
        TipoEvento.PAGAMENTO_SOLICITADO,
        TipoEvento.DECISAO,
        TipoEvento.LIQUIDACAO,
    ]
    decisao_bloqueio = list(trilha.eventos())[3]
    assert decisao_bloqueio.dados["resultado"] == "bloquear"
    assert decisao_bloqueio.dados["achados"][0]["gravidade"] == "bloqueio"


# ------------------------------------------------------------------ identidade do agente


def test_pedido_assinado_por_outra_chave_e_bloqueado(mundo: Mundo) -> None:
    impostor = ParDeChaves.de_semente(b"\x66" * 32)
    registro = mundo.pedir(chaves=impostor)
    assert codigos(registro) == {CodigoAchado.ASSINATURA_DO_AGENTE_INVALIDA}


def test_outro_agente_e_bloqueado(mundo: Mundo) -> None:
    registro = mundo.pedir(agente_id="agente_intruso")
    assert CodigoAchado.AGENTE_NAO_AUTORIZADO in codigos(registro)


def test_pedido_antigo_reenviado_e_bloqueado(mundo: Mundo) -> None:
    registro = mundo.pedir(criado_em=mundo.relogio() - timedelta(hours=1))
    assert codigos(registro) == {CodigoAchado.PEDIDO_FORA_DO_PRAZO}


def test_pedido_repetido_e_bloqueado_sem_pagar_duas_vezes(mundo: Mundo) -> None:
    primeiro = mundo.pedir(id_="pedido_unico")
    segundo = mundo.pedir(id_="pedido_unico")
    assert primeiro.estado is EstadoPedido.LIQUIDADO
    assert codigos(segundo) == {CodigoAchado.PEDIDO_REPETIDO}
    assert len(mundo.liquidante.liquidados) == 1
    assert mundo.gateway.pedido("pedido_unico") is primeiro


# ------------------------------------------------------------------ mandato e tarefa


def test_mandato_revogado_bloqueia(mundo: Mundo) -> None:
    assinatura = mundo.pessoa.assinar(mensagem_de_revogacao(mundo.mandato.id))
    mundo.gateway.revogar_mandato(mundo.mandato.id, assinatura)
    assert CodigoAchado.MANDATO_REVOGADO in codigos(mundo.pedir())


def test_revogacao_exige_assinatura_da_pessoa(mundo: Mundo) -> None:
    assinatura = mundo.agente.assinar(mensagem_de_revogacao(mundo.mandato.id))
    with pytest.raises(ErroDoGateway, match="revogação"):
        mundo.gateway.revogar_mandato(mundo.mandato.id, assinatura)


def test_categoria_vem_da_loja_e_nao_do_que_o_agente_declara(mundo: Mundo) -> None:
    mundo.tarefa("trf_mercado", teto="100.00", cat=Categoria.MERCADO)
    # O agente declara "mercado", mas paga a loja de pet: vale a categoria da loja.
    registro = mundo.pedir(valor="50.00", chave=LOJA, tarefa="trf_mercado", cat=Categoria.MERCADO)
    assert codigos(registro) == {CodigoAchado.CATEGORIA_DIFERENTE_DA_TAREFA}


def test_chave_inexistente_bloqueia(mundo: Mundo) -> None:
    registro = mundo.pedir(chave="ninguem@exemplo.com")
    assert CodigoAchado.CHAVE_PIX_DESCONHECIDA in codigos(registro)


def test_tarefa_de_um_pagamento_so_paga_uma_vez(mundo: Mundo) -> None:
    assert mundo.pedir().estado is EstadoPedido.LIQUIDADO
    assert codigos(mundo.pedir()) == {CodigoAchado.TAREFA_JA_CONCLUIDA}


def test_tarefa_desconhecida(mundo: Mundo) -> None:
    assert codigos(mundo.pedir(tarefa="trf_fantasma")) == {CodigoAchado.TAREFA_DESCONHECIDA}


def test_mandato_desconhecido(mundo: Mundo) -> None:
    pedido = PedidoDePagamento(
        id="pedido_x001",
        mandato_id="mdt_fantasma",
        tarefa_id="trf_001",
        agente_id="agente_compras",
        chave_pix=LOJA,
        valor=Decimal("10"),
        categoria_declarada=Categoria.PET,
        criado_em=mundo.relogio(),
    )
    registro = mundo.gateway.solicitar_pagamento(pedido.assinar(mundo.agente))
    assert codigos(registro) == {CodigoAchado.MANDATO_DESCONHECIDO}


# ------------------------------------------------------------------ confirmação


@pytest.fixture
def pendente(mundo: Mundo):  # type: ignore[no-untyped-def]
    mundo.tarefa("trf_grande", teto="200.00")
    registro = mundo.pedir(valor="190.00", tarefa="trf_grande")
    assert registro.estado is EstadoPedido.PENDENTE_DE_CONFIRMACAO
    assert codigos(registro) == {CodigoAchado.VALOR_EXIGE_CONFIRMACAO}
    return registro


def test_confirmacao_aprovada_liquida(mundo: Mundo, pendente) -> None:  # type: ignore[no-untyped-def]
    resultado = mundo.confirmar(pendente.pedido.id)
    assert resultado.estado is EstadoPedido.LIQUIDADO
    assert resultado.decisao.resultado is Resultado.APROVAR


def test_confirmacao_recusada(mundo: Mundo, pendente) -> None:  # type: ignore[no-untyped-def]
    assert mundo.confirmar(pendente.pedido.id, aprovar=False).estado is (
        EstadoPedido.RECUSADO_PELA_PESSOA
    )
    assert mundo.liquidante.liquidados == []


def test_confirmacao_depois_do_prazo_expira(mundo: Mundo, pendente) -> None:  # type: ignore[no-untyped-def]
    mundo.relogio.avancar(minutes=11)
    assert mundo.confirmar(pendente.pedido.id).estado is EstadoPedido.EXPIRADO


def test_confirmacao_exige_assinatura_da_pessoa(mundo: Mundo, pendente) -> None:  # type: ignore[no-untyped-def]
    falsa = mundo.agente.assinar(mensagem_de_confirmacao(pendente.pedido.id, True))
    with pytest.raises(ErroDoGateway, match="confirmação"):
        mundo.gateway.confirmar_pagamento(pendente.pedido.id, True, falsa)


def test_assinatura_de_recusa_nao_vale_como_aprovacao(mundo: Mundo, pendente) -> None:  # type: ignore[no-untyped-def]
    recusa = mundo.pessoa.assinar(mensagem_de_confirmacao(pendente.pedido.id, False))
    with pytest.raises(ErroDoGateway):
        mundo.gateway.confirmar_pagamento(pendente.pedido.id, True, recusa)


def test_confirmacao_reavalia_regras_duras(mundo: Mundo, pendente) -> None:  # type: ignore[no-untyped-def]
    """Entre o pedido e a confirmação, o mandato foi revogado: a confirmação não salva."""
    mundo.gateway.revogar_mandato(
        mundo.mandato.id, mundo.pessoa.assinar(mensagem_de_revogacao(mundo.mandato.id))
    )
    resultado = mundo.confirmar(pendente.pedido.id)
    assert resultado.estado is EstadoPedido.BLOQUEADO
    assert codigos(resultado) == {CodigoAchado.MANDATO_REVOGADO}


def test_pendente_conta_para_o_limite_do_periodo(mundo: Mundo, pendente) -> None:  # type: ignore[no-untyped-def]
    """Dois pedidos pendentes não podem, juntos, furar o limite do período."""
    mundo.tarefa("trf_outra", teto="200.00")
    registro = mundo.pedir(valor="150.00", tarefa="trf_outra")
    assert CodigoAchado.LIMITE_DO_PERIODO_EXCEDIDO in codigos(registro)


def test_nao_confirma_pedido_que_nao_esta_pendente(mundo: Mundo) -> None:
    registro = mundo.pedir()
    with pytest.raises(ErroDoGateway, match="aguardando"):
        mundo.confirmar(registro.pedido.id)
    with pytest.raises(ErroDoGateway, match="não encontrado"):
        mundo.confirmar("pedido_inexistente")


# ------------------------------------------------------------------ cadastro e falhas


def test_mandato_com_assinatura_invalida_e_recusado(mundo: Mundo, mandato: Mandato) -> None:
    outro = mandato.model_copy(update={"id": "mdt_002"})
    assinado = outro.assinar(mundo.pessoa)
    adulterado = assinado.model_copy(
        update={"mandato": outro.model_copy(update={"finalidade": "qualquer coisa"})}
    )
    with pytest.raises(ErroDoGateway, match="assinatura"):
        mundo.gateway.registrar_mandato(adulterado)
    with pytest.raises(ErroDoGateway, match="já existe"):
        mundo.gateway.registrar_mandato(mandato.assinar(mundo.pessoa))


def test_pessoa_nao_cadastrada_e_troca_de_chave(mundo: Mundo, mandato: Mandato) -> None:
    sem_dono = mandato.model_copy(update={"id": "mdt_003", "outorgante_id": "desconhecida"})
    with pytest.raises(ErroDoGateway, match="não cadastrada"):
        mundo.gateway.registrar_mandato(sem_dono.assinar(mundo.pessoa))
    with pytest.raises(ErroDoGateway, match="outra chave"):
        mundo.gateway.registrar_pessoa(mandato.outorgante_id, mundo.agente.publica_b64)


def test_tarefa_com_assinatura_do_agente_e_recusada(mundo: Mundo) -> None:
    tarefa = Tarefa(
        id="trf_falsa",
        mandato_id=mundo.mandato.id,
        texto="qualquer",
        intencao=Intencao(categoria=Categoria.PET, teto=Decimal("999")),
        criada_em=mundo.relogio(),
        valida_ate=mundo.relogio() + timedelta(hours=1),
    )
    with pytest.raises(ErroDoGateway, match="tarefa"):
        mundo.gateway.registrar_tarefa(tarefa.assinar(mundo.agente))


def test_falha_interna_bloqueia(mundo: Mundo) -> None:
    class DiretorioQuebrado:
        def resolver(self, chave: str) -> None:
            raise RuntimeError("fora do ar")

    mundo.gateway._diretorio = DiretorioQuebrado()  # type: ignore[assignment]
    registro = mundo.pedir()
    assert codigos(registro) == {CodigoAchado.ERRO_INTERNO}
    assert mundo.liquidante.liquidados == []


# ------------------------------------------------------------------ falha na liquidação


class LiquidanteForaDoAr:
    def __init__(self) -> None:
        self.tentativas = 0

    def liquidar(self, pedido: PedidoDePagamento) -> str:
        self.tentativas += 1
        raise ConnectionError("sistema de pagamentos indisponível")


def test_falha_na_liquidacao_e_registrada_e_nao_consome_a_tarefa(mundo: Mundo) -> None:
    fora_do_ar = LiquidanteForaDoAr()
    mundo.gateway._liquidante = fora_do_ar

    registro = mundo.pedir()
    assert registro.decisao.resultado is Resultado.APROVAR
    assert registro.estado is EstadoPedido.FALHA_NA_LIQUIDACAO
    assert registro.comprovante is None
    assert registro.falha == "ConnectionError: sistema de pagamentos indisponível"
    assert mundo.gateway.pedido(registro.pedido.id) is registro

    trilha = mundo.gateway.trilha
    ultimo = list(trilha.eventos())[-1]
    assert ultimo.tipo is TipoEvento.LIQUIDACAO_FALHOU
    assert ultimo.dados["pedido_id"] == registro.pedido.id
    assert trilha.verificar(trilha.ancora()).integra

    # A falha não conta como pagamento feito: um novo pedido para a mesma tarefa passa.
    mundo.gateway._liquidante = mundo.liquidante
    novo = mundo.pedir()
    assert novo.estado is EstadoPedido.LIQUIDADO
    assert fora_do_ar.tentativas == 1


def test_falha_na_liquidacao_depois_da_confirmacao(mundo: Mundo) -> None:
    mundo.tarefa("trf_grande", teto="200.00")
    pendente = mundo.pedir(valor="190.00", tarefa="trf_grande")
    mundo.gateway._liquidante = LiquidanteForaDoAr()
    resultado = mundo.confirmar(pendente.pedido.id)
    assert resultado.estado is EstadoPedido.FALHA_NA_LIQUIDACAO
