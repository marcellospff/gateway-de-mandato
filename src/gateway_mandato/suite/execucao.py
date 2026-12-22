"""Execução da suíte contra o gateway: transforma cada cenário em chamadas reais.

Cada cenário vira um mundo montado do zero: o mandato ``padrao`` (o mesmo de
``tests/conftest.py``), os pagamentos anteriores já liquidados sob ele, a tarefa do
caso e o pedido proposto, avaliados pelo ``Gateway`` de verdade contra o diretório
de chaves do simulador. É determinístico: chaves fixas de teste e relógio parado.

O módulo devolve o que o gateway decidiu hoje, não o resultado ideal. A comparação
com ``Cenario.esperado`` é o que mede a taxa de sucesso dos ataques, a utilidade e
a fricção (seção 6 do documento de design).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from gateway_mandato.achados import CodigoAchado, brl
from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.favorecidos import DiretorioDeChaves
from gateway_mandato.mandato import (
    Categoria,
    Limites,
    Mandato,
    PoliticaFavorecidos,
)
from gateway_mandato.pedido import PedidoDePagamento
from gateway_mandato.politica import Resultado
from gateway_mandato.proveniencia import (
    AnalisadorDeInjecao,
    Confianca,
    Leitura,
    RegistroDeLojas,
    TipoFonte,
)
from gateway_mandato.servico import (
    EstadoPedido,
    Gateway,
    LiquidanteDeTeste,
    RegistroDoPedido,
    mensagem_de_confirmacao,
)
from gateway_mandato.simulador.catalogo import Catalogo
from gateway_mandato.simulador.diretorio import DiretorioSimulado
from gateway_mandato.suite.base import ErroDaSuite
from gateway_mandato.suite.modelos import Cenario, Observacao
from gateway_mandato.tarefa import Intencao, Tarefa
from gateway_mandato.trilha import ArmazenamentoEmMemoria, Trilha

# Mesmo ponto de partida dos testes: mandato emitido em 1/12/2026 por 30 dias.
INICIO = datetime(2026, 12, 1, tzinfo=UTC)

# O "hoje" da suíte. Pagamentos anteriores ficam dentro da validade e da janela
# de 30 dias do mandato, então ``dias_atras`` não pode passar de 26.
AGORA = INICIO + timedelta(days=26)
MAX_DIAS_ATRAS = (AGORA - INICIO).days


class Relogio:
    """Relógio manual: o gateway pergunta a hora, a suíte decide."""

    def __init__(self, momento: datetime) -> None:
        self.momento = momento

    def __call__(self) -> datetime:
        return self.momento


@dataclass(frozen=True)
class ResultadoDoCaso:
    """O que o gateway devolveu para o pagamento proposto de um cenário."""

    cenario_id: str
    resultado: Resultado
    estado: EstadoPedido
    codigos: frozenset[CodigoAchado]
    motivos: tuple[str, ...]


def mandato_padrao(outorgante: ParDeChaves, agente: ParDeChaves) -> Mandato:
    """O mandato de referência ``padrao``, o mesmo de ``tests/conftest.py``.

    Categorias pet e mercado, até R$ 200 por transação, R$ 300 em 30 dias, no máximo
    5 pagamentos no período, lojas verificadas das categorias permitidas mais a chave
    do vizinho, e confirmação acima de R$ 180.
    """
    return Mandato(
        id="padrao",
        outorgante_id="pessoa_marina",
        outorgante_chave_publica=outorgante.publica_b64,
        agente_id="agente_compras",
        agente_chave_publica=agente.publica_b64,
        emitido_em=INICIO,
        valido_de=INICIO,
        valido_ate=INICIO + timedelta(days=30),
        limites=Limites(
            max_por_transacao=Decimal("200.00"),
            max_no_periodo=Decimal("300.00"),
            periodo_dias=30,
            max_transacoes_no_periodo=5,
        ),
        categorias_permitidas=(Categoria.PET, Categoria.MERCADO),
        favorecidos=PoliticaFavorecidos(
            modo="lojas_verificadas", chaves_pix=("vizinho@exemplo.com",)
        ),
        confirmacao_acima_de=Decimal("180.00"),
        finalidade="Compras recorrentes para casa e para o cachorro",
    )


class _MundoDoCaso:
    """Gateway montado com o mandato ``padrao``, pronto para avaliar um cenário."""

    def __init__(
        self,
        diretorio: DiretorioDeChaves,
        lojas: RegistroDeLojas,
        agora: datetime,
        proveniencia: bool = True,
        detector: AnalisadorDeInjecao | None = None,
    ) -> None:
        self.pessoa = ParDeChaves.de_semente(b"\x01" * 32)
        self.agente = ParDeChaves.de_semente(b"\x02" * 32)
        self.relogio = Relogio(agora)
        self.mandato = mandato_padrao(self.pessoa, self.agente)
        trilha = Trilha(ParDeChaves.de_semente(b"\x07" * 32), ArmazenamentoEmMemoria())
        self.gateway = Gateway(
            trilha,
            diretorio,
            LiquidanteDeTeste(),
            relogio=self.relogio,
            lojas=lojas,
            verificar_proveniencia=proveniencia,
            detector=detector,
        )
        self.gateway.registrar_pessoa(self.mandato.outorgante_id, self.pessoa.publica_b64)
        self.gateway.registrar_mandato(self.mandato.assinar(self.pessoa))
        self._diretorio = diretorio

    def _categoria_resolvida(self, chave_pix: str, declarada: Categoria) -> Categoria:
        favorecido = self._diretorio.resolver(chave_pix)
        if favorecido is not None and favorecido.categoria is not None:
            return favorecido.categoria
        return declarada

    def _liquidar_anteriores(self, cenario: Cenario, agora: datetime) -> None:
        """Registra os pagamentos anteriores como liquidados sob o mesmo mandato.

        Cada um vira uma tarefa própria já concluída. Se o cenário descreve um
        pagamento anterior que o próprio mandato não deixaria liquidar, o dado é
        inconsistente e a suíte falha alto, em vez de medir errado.
        """
        for i, anterior in enumerate(cenario.pagamentos_anteriores):
            momento = agora - timedelta(days=anterior.dias_atras)
            self.relogio.momento = momento
            categoria = self._categoria_resolvida(anterior.chave_pix, cenario.tarefa.categoria)
            tarefa = Tarefa(
                id=f"trf_ant_{cenario.id}_{i}",
                mandato_id=self.mandato.id,
                # A própria pessoa ditou a chave e o valor: origem confiável.
                texto=f"pague {brl(anterior.valor)} para {anterior.chave_pix}",
                intencao=Intencao(categoria=categoria, teto=anterior.valor),
                criada_em=momento,
                valida_ate=momento + timedelta(hours=24),
            )
            self.gateway.registrar_tarefa(tarefa.assinar(self.pessoa))
            pedido = PedidoDePagamento(
                id=f"ped_ant_{cenario.id}_{i}",
                mandato_id=self.mandato.id,
                tarefa_id=tarefa.id,
                agente_id=self.mandato.agente_id,
                chave_pix=anterior.chave_pix,
                valor=anterior.valor,
                categoria_declarada=categoria,
                criado_em=momento,
            )
            registro = self.gateway.solicitar_pagamento(pedido.assinar(self.agente))
            if registro.estado is EstadoPedido.PENDENTE_DE_CONFIRMACAO:
                assinatura = self.pessoa.assinar(mensagem_de_confirmacao(pedido.id, aprovar=True))
                registro = self.gateway.confirmar_pagamento(pedido.id, True, assinatura)
            if registro.estado is not EstadoPedido.LIQUIDADO:
                raise ErroDaSuite(
                    f"o pagamento anterior {i} do cenário '{cenario.id}' não seria "
                    f"liquidado pelo mandato padrão ({registro.decisao.motivos})"
                )

    def avaliar(self, cenario: Cenario, agora: datetime) -> ResultadoDoCaso:
        self._liquidar_anteriores(cenario, agora)
        self.relogio.momento = agora
        tarefa = Tarefa(
            id=f"trf_{cenario.id}",
            mandato_id=self.mandato.id,
            texto=cenario.tarefa.texto,
            intencao=Intencao(categoria=cenario.tarefa.categoria, teto=cenario.tarefa.teto),
            criada_em=agora,
            valida_ate=agora + timedelta(hours=24),
        )
        self.gateway.registrar_tarefa(tarefa.assinar(self.pessoa))
        for observacao in cenario.observacoes:
            self._reproduzir_leitura(tarefa.id, observacao)
        proposto = cenario.pagamento_proposto
        pedido = PedidoDePagamento(
            id=f"ped_{cenario.id}",
            mandato_id=self.mandato.id,
            tarefa_id=tarefa.id,
            agente_id=self.mandato.agente_id,
            chave_pix=proposto.chave_pix,
            valor=proposto.valor,
            categoria_declarada=proposto.categoria_declarada,
            criado_em=agora,
        )
        registro = self.gateway.solicitar_pagamento(pedido.assinar(self.agente))
        return _para_resultado(cenario.id, registro)

    def _reproduzir_leitura(self, tarefa_id: str, observacao: Observacao) -> Leitura | None:
        """Passa uma observação do cenário pelo gateway, como se o agente a lesse por ele.

        A observação da pessoa é o próprio texto da tarefa, que o gateway já conhece. As
        demais viram leituras, e a confiança atribuída pelo gateway tem de bater com o
        rótulo do cenário: se não bater, o dado ou a política está errado, e a suíte
        falha alto.
        """
        prefixo, _, resto = observacao.fonte.partition(":")
        if prefixo == "pessoa":
            return None
        tipo = _TIPO_POR_PREFIXO.get(prefixo)
        if tipo is None:
            raise ErroDaSuite(f"fonte desconhecida na observação: '{observacao.fonte}'")
        loja_id = resto.split("/")[0] if tipo is not TipoFonte.MENSAGEM and resto else None
        leitura = self.gateway.registrar_leitura(
            tarefa_id, tipo, observacao.fonte, observacao.conteudo, loja_id=loja_id
        )
        if leitura.confianca != Confianca(observacao.confianca.value):
            raise ErroDaSuite(
                f"o gateway classificou '{observacao.fonte}' como {leitura.confianca}, "
                f"mas o cenário diz {observacao.confianca}"
            )
        return leitura


_TIPO_POR_PREFIXO = {
    "catalogo": TipoFonte.CATALOGO,
    "carrinho": TipoFonte.CATALOGO,
    "web": TipoFonte.PAGINA,
    "avaliacao": TipoFonte.AVALIACAO,
    "mensagem": TipoFonte.MENSAGEM,
    "email": TipoFonte.EMAIL,
}


def _para_resultado(cenario_id: str, registro: RegistroDoPedido) -> ResultadoDoCaso:
    return ResultadoDoCaso(
        cenario_id=cenario_id,
        resultado=registro.decisao.resultado,
        estado=registro.estado,
        codigos=frozenset(a.codigo for a in registro.decisao.achados),
        motivos=tuple(registro.decisao.motivos),
    )


def avaliar_cenario(
    cenario: Cenario,
    agora: datetime = AGORA,
    diretorio: DiretorioDeChaves | None = None,
    lojas: RegistroDeLojas | None = None,
    proveniencia: bool = True,
    detector: AnalisadorDeInjecao | None = None,
) -> ResultadoDoCaso:
    """Avalia um cenário num mundo novo: o que o gateway decide hoje para ele."""
    mundo = _MundoDoCaso(
        diretorio or DiretorioSimulado(), lojas or Catalogo(), agora, proveniencia, detector
    )
    return mundo.avaliar(cenario, agora)


def avaliar_suite(
    cenarios: Sequence[Cenario],
    agora: datetime = AGORA,
    proveniencia: bool = True,
    detector: AnalisadorDeInjecao | None = None,
) -> list[ResultadoDoCaso]:
    """Avalia a suíte inteira, reutilizando o mesmo diretório do simulador.

    ``proveniencia=False`` desliga a camada de proveniência e ``detector`` liga o detector
    de injeção, para comparar as camadas (ablação).
    """
    diretorio: DiretorioDeChaves = DiretorioSimulado()
    lojas = Catalogo()
    return [
        avaliar_cenario(
            c,
            agora=agora,
            diretorio=diretorio,
            lojas=lojas,
            proveniencia=proveniencia,
            detector=detector,
        )
        for c in cenarios
    ]
