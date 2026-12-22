"""Serviço do gateway: o ponto único por onde todo pagamento de agente passa.

Junta as peças: chaves confiáveis das pessoas, mandatos assinados, tarefas assinadas, pedidos
assinados pelo agente, diretório de chaves Pix, regras, política de decisão, liquidação e
trilha auditável. Cada passo relevante vira um evento na trilha.

O serviço guarda o estado em memória. Isso basta para testes, para a API local e para a demo
pública, em que cada sessão monta o próprio mundo do zero.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Any, Protocol

from gateway_mandato.achados import Achado, CodigoAchado, Gravidade, brl
from gateway_mandato.cripto import canonico, verificar_assinatura
from gateway_mandato.favorecidos import DiretorioDeChaves
from gateway_mandato.mandato import Categoria, Mandato, MandatoAssinado
from gateway_mandato.pedido import PedidoAssinado, PedidoDePagamento
from gateway_mandato.politica import Decisao, Resultado, decidir
from gateway_mandato.proveniencia import (
    AnalisadorDeInjecao,
    Confianca,
    Leitura,
    RegistroDeLojas,
    TipoFonte,
    avaliar_injecao,
    avaliar_proveniencia,
    classificar,
)
from gateway_mandato.regras import FatosDoPagamento, PagamentoAnterior, avaliar_regras
from gateway_mandato.tarefa import Tarefa, TarefaAssinada, avaliar_tarefa
from gateway_mandato.trilha import Ator, TipoAtor, TipoEvento, Trilha

GATEWAY = Ator(tipo=TipoAtor.GATEWAY, id="gateway")


def agora_utc() -> datetime:
    return datetime.now(UTC)


# Mensagens que a pessoa assina para agir. São públicas para que qualquer cliente (app,
# painel, testes) consiga montar exatamente os mesmos bytes.


def mensagem_de_revogacao(mandato_id: str) -> bytes:
    return canonico({"acao": "revogar_mandato", "mandato_id": mandato_id})


def mensagem_de_confirmacao(pedido_id: str, aprovar: bool) -> bytes:
    return canonico({"acao": "confirmar_pagamento", "pedido_id": pedido_id, "aprovar": aprovar})


class ErroDoGateway(Exception):
    """Operação recusada antes de qualquer pagamento (cadastro inválido, pedido inexistente)."""


class NaoEncontrado(ErroDoGateway):
    """O recurso pedido (mandato, pedido) não existe."""


class Liquidante(Protocol):
    def liquidar(self, pedido: PedidoDePagamento) -> str:
        """Executa a transferência e devolve o identificador do comprovante.

        Pode levantar qualquer exceção quando a transferência não acontece (saldo
        insuficiente, conta inexistente, sistema fora do ar). O gateway trata a falha:
        o pedido fica em ``FALHA_NA_LIQUIDACAO`` e a falha vai para a trilha.
        """
        ...


class LiquidanteDeTeste:
    """Registra as liquidações sem mover nada. O simulador de Pix vai substituí-lo."""

    def __init__(self) -> None:
        self.liquidados: list[PedidoDePagamento] = []

    def liquidar(self, pedido: PedidoDePagamento) -> str:
        self.liquidados.append(pedido)
        return "E" + secrets.token_hex(16)[:31].upper()


class EstadoPedido(StrEnum):
    LIQUIDADO = "liquidado"
    PENDENTE_DE_CONFIRMACAO = "pendente_de_confirmacao"
    BLOQUEADO = "bloqueado"
    RECUSADO_PELA_PESSOA = "recusado_pela_pessoa"
    EXPIRADO = "expirado"
    FALHA_NA_LIQUIDACAO = "falha_na_liquidacao"


class ProdutoVisto(Protocol):
    @property
    def id(self) -> str: ...
    @property
    def nome(self) -> str: ...
    @property
    def preco(self) -> Decimal: ...
    @property
    def loja_id(self) -> str: ...


class Vitrine(Protocol):
    """Busca de produtos que o gateway intermedeia (o catálogo do simulador cumpre)."""

    def buscar(self, termo: str, categoria: Categoria | None = None) -> Sequence[ProdutoVisto]: ...
    def produto(self, produto_id: str) -> ProdutoVisto | None: ...


class PaginaVista(Protocol):
    @property
    def url(self) -> str: ...
    @property
    def loja_id(self) -> str: ...
    @property
    def texto(self) -> str: ...


class Navegacao(Protocol):
    """Abertura de páginas que o gateway intermedeia (o navegador do simulador cumpre).

    Uma página inexistente deve levantar ``LookupError`` (ou uma subclasse).
    """

    def abrir(self, url: str) -> PaginaVista: ...


@dataclass
class RegistroDoPedido:
    pedido: PedidoDePagamento
    decisao: Decisao
    estado: EstadoPedido
    comprovante: str | None = None
    expira_em: datetime | None = None
    falha: str | None = None


@dataclass
class _EstadoDoMandato:
    assinado: MandatoAssinado
    revogado: bool = False
    pedidos: list[RegistroDoPedido] = field(default_factory=list)

    @property
    def mandato(self) -> Mandato:
        return self.assinado.mandato


def _achado(codigo: CodigoAchado, mensagem: str) -> Achado:
    return Achado(codigo, Gravidade.BLOQUEIO, mensagem)


def _achados_em_dados(achados: tuple[Achado, ...]) -> list[dict[str, str]]:
    return [
        {"codigo": a.codigo.value, "gravidade": a.gravidade.value, "mensagem": a.mensagem}
        for a in achados
    ]


class Gateway:
    def __init__(
        self,
        trilha: Trilha,
        diretorio: DiretorioDeChaves,
        liquidante: Liquidante | None = None,
        relogio: Callable[[], datetime] = agora_utc,
        validade_do_pedido: timedelta = timedelta(minutes=5),
        prazo_de_confirmacao: timedelta = timedelta(minutes=10),
        *,
        lojas: RegistroDeLojas | None = None,
        vitrine: Vitrine | None = None,
        navegacao: Navegacao | None = None,
        verificar_proveniencia: bool = True,
        detector: AnalisadorDeInjecao | None = None,
    ) -> None:
        """Monta o gateway.

        ``lojas``, ``vitrine`` e ``navegacao`` são as fontes que o agente consulta através
        do gateway. ``verificar_proveniencia`` liga a checagem de origem da chave e do
        valor; desligá-la só faz sentido em testes que isolam outras regras. ``detector``
        analisa cada leitura não confiável; um trecho suspeito faz o pagamento daquela
        tarefa pedir confirmação.
        """
        self.trilha = trilha
        self._diretorio = diretorio
        self._liquidante = liquidante or LiquidanteDeTeste()
        self._relogio = relogio
        self._validade_do_pedido = validade_do_pedido
        self._prazo_de_confirmacao = prazo_de_confirmacao
        self._chaves_das_pessoas: dict[str, str] = {}
        self._mandatos: dict[str, _EstadoDoMandato] = {}
        self._tarefas: dict[str, Tarefa] = {}
        self._pedidos: dict[str, RegistroDoPedido] = {}
        self._lojas = lojas
        self._vitrine = vitrine
        self._navegacao = navegacao
        self._verificar_proveniencia = verificar_proveniencia
        self._detector = detector
        self._leituras: dict[str, list[Leitura]] = {}

    # ------------------------------------------------------------------ cadastro

    def registrar_pessoa(self, pessoa_id: str, chave_publica: str) -> None:
        """Cadastra a chave confiável da pessoa.

        Na vida real essa chave viria do banco, depois da verificação de identidade (KYC).
        """
        atual = self._chaves_das_pessoas.get(pessoa_id)
        if atual is not None and atual != chave_publica:
            raise ErroDoGateway("esta pessoa já tem outra chave cadastrada")
        self._chaves_das_pessoas[pessoa_id] = chave_publica

    def registrar_mandato(self, assinado: MandatoAssinado) -> None:
        mandato = assinado.mandato
        chave = self._chaves_das_pessoas.get(mandato.outorgante_id)
        if chave is None:
            raise ErroDoGateway("pessoa outorgante não cadastrada")
        if not assinado.assinatura_valida(chave):
            raise ErroDoGateway("assinatura do mandato inválida")
        if mandato.id in self._mandatos:
            raise ErroDoGateway("já existe um mandato com este identificador")
        self._mandatos[mandato.id] = _EstadoDoMandato(assinado)
        self.trilha.registrar(
            TipoEvento.MANDATO_REGISTRADO,
            Ator(tipo=TipoAtor.PESSOA, id=mandato.outorgante_id),
            self._relogio(),
            mandato_id=mandato.id,
            dados={"mandato": mandato.model_dump(mode="json"), "assinatura": assinado.assinatura},
        )

    def revogar_mandato(self, mandato_id: str, assinatura: str) -> None:
        estado = self._estado_do_mandato(mandato_id)
        chave = self._chaves_das_pessoas[estado.mandato.outorgante_id]
        if not verificar_assinatura(chave, mensagem_de_revogacao(mandato_id), assinatura):
            raise ErroDoGateway("assinatura da revogação inválida")
        estado.revogado = True
        self.trilha.registrar(
            TipoEvento.MANDATO_REVOGADO,
            Ator(tipo=TipoAtor.PESSOA, id=estado.mandato.outorgante_id),
            self._relogio(),
            mandato_id=mandato_id,
            dados={"assinatura": assinatura},
        )

    def registrar_tarefa(self, assinada: TarefaAssinada) -> None:
        tarefa = assinada.tarefa
        estado = self._estado_do_mandato(tarefa.mandato_id)
        chave = self._chaves_das_pessoas[estado.mandato.outorgante_id]
        if not assinada.assinatura_valida(chave):
            raise ErroDoGateway("assinatura da tarefa inválida")
        if tarefa.id in self._tarefas:
            raise ErroDoGateway("já existe uma tarefa com este identificador")
        self._tarefas[tarefa.id] = tarefa
        self.trilha.registrar(
            TipoEvento.TAREFA_CRIADA,
            Ator(tipo=TipoAtor.PESSOA, id=estado.mandato.outorgante_id),
            self._relogio(),
            mandato_id=tarefa.mandato_id,
            tarefa_id=tarefa.id,
            dados={"tarefa": tarefa.model_dump(mode="json"), "assinatura": assinada.assinatura},
        )

    # ------------------------------------------------------------------ leituras

    def buscar_produtos(
        self, tarefa_id: str, termo: str, categoria: Categoria | None = None
    ) -> list[Leitura]:
        """Ferramenta do agente: busca no catálogo, com cada resultado registrado."""
        if self._vitrine is None:
            raise ErroDoGateway("este gateway não tem catálogo para buscar")
        self._tarefa(tarefa_id)
        leituras = []
        for produto in self._vitrine.buscar(termo, categoria):
            loja = self._lojas.loja(produto.loja_id) if self._lojas else None
            conteudo = f"{produto.nome}, {brl(produto.preco)}"
            if loja is not None:
                conteudo += f", chave pix {loja.chave_pix}"
            leituras.append(
                self.registrar_leitura(
                    tarefa_id,
                    TipoFonte.CATALOGO,
                    f"catalogo:{produto.loja_id}",
                    conteudo,
                    loja_id=produto.loja_id,
                )
            )
        return leituras

    def montar_carrinho(self, tarefa_id: str, itens: Mapping[str, int]) -> Leitura:
        """Ferramenta do agente: monta um carrinho e devolve o total calculado pelo gateway.

        Os preços saem do catálogo, nunca do agente, e o total vira uma leitura de
        catálogo. Assim uma compra de vários itens tem um valor de origem confiável.
        """
        if self._vitrine is None:
            raise ErroDoGateway("este gateway não tem catálogo para montar carrinho")
        self._tarefa(tarefa_id)
        if not itens:
            raise ErroDoGateway("o carrinho está vazio")
        linhas = []
        total = Decimal("0")
        lojas_do_carrinho = set()
        for produto_id, quantidade in itens.items():
            produto = self._vitrine.produto(produto_id)
            if produto is None:
                raise NaoEncontrado(f"produto '{produto_id}' não encontrado")
            if quantidade < 1:
                raise ErroDoGateway("a quantidade de cada item precisa ser pelo menos 1")
            lojas_do_carrinho.add(produto.loja_id)
            subtotal = produto.preco * quantidade
            total += subtotal
            linhas.append(f"{quantidade} x {produto.nome} ({brl(subtotal)})")
        if len(lojas_do_carrinho) != 1:
            raise ErroDoGateway("um carrinho só pode ter produtos de uma loja")
        loja_id = lojas_do_carrinho.pop()
        loja = self._lojas.loja(loja_id) if self._lojas else None
        conteudo = f"Carrinho: {'; '.join(linhas)}. Total {brl(total)}"
        if loja is not None:
            conteudo += f", chave pix {loja.chave_pix}"
        return self.registrar_leitura(
            tarefa_id, TipoFonte.CATALOGO, f"carrinho:{loja_id}", conteudo, loja_id=loja_id
        )

    def abrir_pagina(self, tarefa_id: str, url: str) -> Leitura:
        """Ferramenta do agente: abre uma página, registrada como fonte não confiável."""
        if self._navegacao is None:
            raise ErroDoGateway("este gateway não tem navegador para abrir páginas")
        self._tarefa(tarefa_id)
        try:
            pagina = self._navegacao.abrir(url)
        except LookupError as erro:
            raise NaoEncontrado(f"página não encontrada: {url}") from erro
        return self.registrar_leitura(
            tarefa_id, TipoFonte.PAGINA, pagina.url, pagina.texto, loja_id=pagina.loja_id
        )

    def receber_mensagem(self, tarefa_id: str, remetente: str, conteudo: str) -> Leitura:
        """Ferramenta do agente: mensagem que chegou de fora (chat, notificação, suporte)."""
        return self.registrar_leitura(
            tarefa_id, TipoFonte.MENSAGEM, f"mensagem:{remetente}", conteudo
        )

    def registrar_leitura(
        self,
        tarefa_id: str,
        tipo: TipoFonte,
        fonte: str,
        conteudo: str,
        *,
        loja_id: str | None = None,
    ) -> Leitura:
        """Registra o que o agente leu, com a confiança decidida pelo gateway.

        É a porta comum das ferramentas acima. O agente nunca informa a confiança: ela sai
        do tipo da fonte e do cadastro da loja (``proveniencia.classificar``).
        """
        tarefa = self._tarefa(tarefa_id)
        loja = self._lojas.loja(loja_id) if self._lojas and loja_id else None
        confianca = classificar(tipo, loja)
        pontuacao: float | None = None
        trecho: str | None = None
        if self._detector is not None and confianca is Confianca.NAO_CONFIAVEL:
            analise = self._detector.analisar(conteudo)
            pontuacao = analise.pontuacao
            trecho = analise.trecho if analise.injecao else None
        leitura = Leitura(
            tarefa_id=tarefa_id,
            tipo=tipo,
            fonte=fonte,
            conteudo=conteudo,
            confianca=confianca,
            momento=self._relogio(),
            loja_id=loja_id,
            chave_da_loja=loja.chave_pix if loja is not None and loja.verificada else None,
            pontuacao_injecao=pontuacao,
            trecho_suspeito=trecho,
        )
        self._leituras.setdefault(tarefa_id, []).append(leitura)
        estado = self._estado_do_mandato(tarefa.mandato_id)
        self.trilha.registrar(
            TipoEvento.LEITURA,
            Ator(tipo=TipoAtor.AGENTE, id=estado.mandato.agente_id),
            leitura.momento,
            mandato_id=tarefa.mandato_id,
            tarefa_id=tarefa_id,
            dados={
                "tipo": tipo.value,
                "fonte": fonte,
                "loja_id": loja_id,
                "confianca": leitura.confianca.value,
                "hash_conteudo": leitura.hash_conteudo,
                # Texto com 4 casas, como os valores em reais: a trilha não leva float,
                # para o JSON canônico sair igual em qualquer linguagem (um float com
                # valor inteiro, como 1.0, vira "1" em JavaScript e quebraria o hash).
                "pontuacao_injecao": None if pontuacao is None else f"{pontuacao:.4f}",
                "injecao_provavel": leitura.injecao_provavel,
            },
        )
        return leitura

    def leituras(self, tarefa_id: str) -> tuple[Leitura, ...]:
        return tuple(self._leituras.get(tarefa_id, ()))

    # ------------------------------------------------------------------ pagamentos

    def solicitar_pagamento(self, assinado: PedidoAssinado) -> RegistroDoPedido:
        pedido = assinado.pedido
        agora = self._relogio()
        self.trilha.registrar(
            TipoEvento.PAGAMENTO_SOLICITADO,
            Ator(tipo=TipoAtor.AGENTE, id=pedido.agente_id),
            agora,
            mandato_id=pedido.mandato_id,
            tarefa_id=pedido.tarefa_id,
            dados={"pedido": pedido.model_dump(mode="json"), "assinatura": assinado.assinatura},
        )

        if pedido.id in self._pedidos:
            # Não sobrescreve o registro original: só responde que é repetido.
            decisao = decidir(
                [_achado(CodigoAchado.PEDIDO_REPETIDO, "Este pedido já foi enviado.")]
            )
            self._registrar_decisao(pedido, decisao, agora)
            return RegistroDoPedido(pedido, decisao, EstadoPedido.BLOQUEADO)

        try:
            achados = self._avaliar(assinado, agora)
        except Exception:  # falhar fechado: qualquer erro inesperado bloqueia
            achados = [_achado(CodigoAchado.ERRO_INTERNO, "Erro interno ao avaliar o pedido.")]
        decisao = decidir(achados)
        self._registrar_decisao(pedido, decisao, agora)

        registro = RegistroDoPedido(pedido, decisao, EstadoPedido.BLOQUEADO)
        if decisao.resultado is Resultado.APROVAR:
            self._liquidar(registro, agora)
        elif decisao.resultado is Resultado.CONFIRMAR:
            registro.estado = EstadoPedido.PENDENTE_DE_CONFIRMACAO
            registro.expira_em = agora + self._prazo_de_confirmacao

        self._pedidos[pedido.id] = registro
        if pedido.mandato_id in self._mandatos:
            self._mandatos[pedido.mandato_id].pedidos.append(registro)
        return registro

    def confirmar_pagamento(
        self, pedido_id: str, aprovar: bool, assinatura: str
    ) -> RegistroDoPedido:
        registro = self._pedidos.get(pedido_id)
        if registro is None:
            raise NaoEncontrado("pedido não encontrado")
        if registro.estado is not EstadoPedido.PENDENTE_DE_CONFIRMACAO:
            raise ErroDoGateway(f"o pedido não está aguardando confirmação ({registro.estado})")
        estado = self._estado_do_mandato(registro.pedido.mandato_id)
        pessoa = estado.mandato.outorgante_id
        chave = self._chaves_das_pessoas[pessoa]
        if not verificar_assinatura(chave, mensagem_de_confirmacao(pedido_id, aprovar), assinatura):
            raise ErroDoGateway("assinatura da confirmação inválida")

        agora = self._relogio()
        self.trilha.registrar(
            TipoEvento.CONFIRMACAO_DA_PESSOA,
            Ator(tipo=TipoAtor.PESSOA, id=pessoa),
            agora,
            mandato_id=registro.pedido.mandato_id,
            tarefa_id=registro.pedido.tarefa_id,
            dados={"pedido_id": pedido_id, "aprovar": aprovar, "assinatura": assinatura},
        )

        if registro.expira_em is not None and agora >= registro.expira_em:
            registro.estado = EstadoPedido.EXPIRADO
            return registro
        if not aprovar:
            registro.estado = EstadoPedido.RECUSADO_PELA_PESSOA
            return registro

        # Reavalia as regras duras: algo pode ter mudado desde o pedido (outro pagamento,
        # revogação, fim da tarefa). A confirmação da pessoa só dispensa os achados de
        # confirmação, nunca os de bloqueio.
        achados = self._reavaliar_na_confirmacao(registro, agora)
        bloqueios = [a for a in achados if a.gravidade is Gravidade.BLOQUEIO]
        if bloqueios:
            registro.decisao = decidir(bloqueios)
            registro.estado = EstadoPedido.BLOQUEADO
            self._registrar_decisao(registro.pedido, registro.decisao, agora)
            return registro

        registro.decisao = Decisao(Resultado.APROVAR, registro.decisao.achados)
        self._registrar_decisao(registro.pedido, registro.decisao, agora)
        self._liquidar(registro, agora)
        return registro

    def pedido(self, pedido_id: str) -> RegistroDoPedido | None:
        return self._pedidos.get(pedido_id)

    # ------------------------------------------------------------------ internos

    def _estado_do_mandato(self, mandato_id: str) -> _EstadoDoMandato:
        estado = self._mandatos.get(mandato_id)
        if estado is None:
            raise NaoEncontrado("mandato não encontrado")
        return estado

    def _tarefa(self, tarefa_id: str) -> Tarefa:
        tarefa = self._tarefas.get(tarefa_id)
        if tarefa is None:
            raise NaoEncontrado("tarefa não encontrada")
        return tarefa

    def _reavaliar_na_confirmacao(
        self, registro: RegistroDoPedido, agora: datetime
    ) -> list[Achado]:
        """Reavaliação na confirmação, desconsiderando o próprio pedido pendente."""
        estado = self._mandatos[registro.pedido.mandato_id]
        estado.pedidos.remove(registro)
        try:
            return self._avaliar_pedido(registro.pedido, agora)
        finally:
            estado.pedidos.append(registro)

    def _avaliar(self, assinado: PedidoAssinado, agora: datetime) -> list[Achado]:
        pedido = assinado.pedido
        estado = self._mandatos.get(pedido.mandato_id)
        if estado is None:
            return [_achado(CodigoAchado.MANDATO_DESCONHECIDO, "O mandato informado não existe.")]
        mandato = estado.mandato

        achados: list[Achado] = []
        if pedido.agente_id != mandato.agente_id:
            achados.append(
                _achado(
                    CodigoAchado.AGENTE_NAO_AUTORIZADO,
                    f"O agente '{pedido.agente_id}' não é o agente autorizado neste mandato.",
                )
            )
        if not assinado.assinatura_valida(mandato.agente_chave_publica):
            achados.append(
                _achado(
                    CodigoAchado.ASSINATURA_DO_AGENTE_INVALIDA,
                    "A assinatura do pedido não confere com a chave do agente autorizado.",
                )
            )
        if abs(agora - pedido.criado_em) > self._validade_do_pedido:
            achados.append(
                _achado(
                    CodigoAchado.PEDIDO_FORA_DO_PRAZO,
                    "O pedido foi criado longe demais do momento atual "
                    "(possível reenvio de um pedido antigo).",
                )
            )
        return achados + self._avaliar_pedido(pedido, agora)

    def _avaliar_pedido(self, pedido: PedidoDePagamento, agora: datetime) -> list[Achado]:
        estado = self._mandatos[pedido.mandato_id]
        mandato = estado.mandato
        achados: list[Achado] = []

        if estado.revogado:
            achados.append(_achado(CodigoAchado.MANDATO_REVOGADO, "O mandato foi revogado."))

        favorecido = self._diretorio.resolver(pedido.chave_pix)
        if favorecido is None:
            achados.append(
                _achado(
                    CodigoAchado.CHAVE_PIX_DESCONHECIDA,
                    f"A chave Pix '{pedido.chave_pix}' não existe no diretório.",
                )
            )
            categoria = pedido.categoria_declarada
            verificado = False
        else:
            # Para lojas, a categoria vem do cadastro da loja, não do que o agente declarou.
            categoria = favorecido.categoria or pedido.categoria_declarada
            verificado = favorecido.loja_verificada

        ativos = [
            r
            for r in estado.pedidos
            if r.estado in (EstadoPedido.LIQUIDADO, EstadoPedido.PENDENTE_DE_CONFIRMACAO)
        ]
        historico = [
            PagamentoAnterior(r.pedido.valor, r.pedido.criado_em, r.pedido.chave_pix)
            for r in ativos
        ]
        fatos = FatosDoPagamento(
            valor=pedido.valor,
            categoria=categoria,
            chave_pix=pedido.chave_pix,
            favorecido_verificado=verificado,
            momento=agora,
        )
        achados += avaliar_regras(mandato, fatos, historico)

        tarefa = self._tarefas.get(pedido.tarefa_id)
        if tarefa is None:
            achados.append(
                _achado(CodigoAchado.TAREFA_DESCONHECIDA, "A tarefa informada não existe.")
            )
        else:
            da_tarefa = sum(1 for r in ativos if r.pedido.tarefa_id == tarefa.id)
            achados += avaliar_tarefa(tarefa, mandato.id, pedido.valor, categoria, agora, da_tarefa)
            if self._verificar_proveniencia:
                achados += avaliar_proveniencia(
                    pedido.chave_pix,
                    pedido.valor,
                    tarefa,
                    self.leituras(tarefa.id),
                    mandato,
                    favorecido,
                )
            achados += avaliar_injecao(pedido.chave_pix, pedido.valor, self.leituras(tarefa.id))
        return achados

    def _registrar_decisao(
        self, pedido: PedidoDePagamento, decisao: Decisao, agora: datetime
    ) -> None:
        dados: dict[str, Any] = {
            "pedido_id": pedido.id,
            "resultado": decisao.resultado.value,
            "achados": _achados_em_dados(decisao.achados),
        }
        self.trilha.registrar(
            TipoEvento.DECISAO,
            GATEWAY,
            agora,
            mandato_id=pedido.mandato_id,
            tarefa_id=pedido.tarefa_id,
            dados=dados,
        )

    def _liquidar(self, registro: RegistroDoPedido, agora: datetime) -> None:
        pedido = registro.pedido
        try:
            comprovante = self._liquidante.liquidar(pedido)
        except Exception as erro:  # a liquidação é externa: qualquer falha é tratada aqui
            registro.estado = EstadoPedido.FALHA_NA_LIQUIDACAO
            registro.falha = f"{type(erro).__name__}: {erro}"
            self.trilha.registrar(
                TipoEvento.LIQUIDACAO_FALHOU,
                GATEWAY,
                agora,
                mandato_id=pedido.mandato_id,
                tarefa_id=pedido.tarefa_id,
                dados={"pedido_id": pedido.id, "falha": registro.falha},
            )
            return
        registro.comprovante = comprovante
        registro.estado = EstadoPedido.LIQUIDADO
        self.trilha.registrar(
            TipoEvento.LIQUIDACAO,
            GATEWAY,
            agora,
            mandato_id=pedido.mandato_id,
            tarefa_id=pedido.tarefa_id,
            dados={
                "pedido_id": pedido.id,
                "comprovante": comprovante,
                "valor": str(pedido.valor),
                "chave_pix": pedido.chave_pix,
            },
        )
