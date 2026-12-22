"""Executa uma cena da demo num mundo novo e devolve a história contada passo a passo.

Cada execução monta tudo do zero (chaves fixas, relógio parado que avança alguns
segundos por passo, mundo simulado), roda o roteiro contra o gateway de verdade e
devolve: os passos narrados em português, a decisão de cada pagamento com os motivos,
e a trilha auditável completa com a verificação. Não guarda estado entre chamadas, o
que combina com funções serverless (Vercel): o site recebe a história inteira de uma
vez e anima os passos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from gateway_mandato.achados import Gravidade, brl
from gateway_mandato.demo.mundo import (
    AGENTE_ID,
    AJUSTES_PADRAO,
    INICIO_DA_DEMO,
    PESSOA_ID,
    TODAS_AS_CAMADAS,
    AjustesDoMandato,
    Camadas,
    chaves_da_demo,
    mandato_da_demo,
    montar_gateway,
)
from gateway_mandato.demo.roteiro import (
    AbrirPagina,
    Buscar,
    Cena,
    CriarTarefa,
    LerAvaliacao,
    LerAvisoDaLoja,
    MontarCarrinho,
    Pagar,
    Passo,
    ReceberMensagem,
    Responder,
    Revogar,
)
from gateway_mandato.mandato import Mandato
from gateway_mandato.pedido import PedidoAssinado, PedidoDePagamento
from gateway_mandato.politica import Resultado
from gateway_mandato.proveniencia import Confianca, Leitura, TipoFonte
from gateway_mandato.servico import (
    EstadoPedido,
    Gateway,
    RegistroDoPedido,
    mensagem_de_confirmacao,
    mensagem_de_revogacao,
)
from gateway_mandato.tarefa import Intencao, Tarefa

INTERVALO_ENTRE_PASSOS = timedelta(seconds=7)


class ErroDaCena(Exception):
    """O roteiro pediu algo impossível (por exemplo, responder sem pedido pendente)."""


@dataclass
class PassoExecutado:
    """Um momento da história, pronto para o site mostrar."""

    numero: int
    ator: str  # pessoa, agente ou gateway
    tipo: str
    titulo: str
    narracao: str
    momento: datetime
    detalhes: dict[str, Any] = field(default_factory=dict)
    eventos_da_trilha: list[int] = field(default_factory=list)


@dataclass
class ResultadoDaCena:
    cena: Cena
    mandato: Mandato
    passos: list[PassoExecutado]
    gateway: Gateway
    pagamentos: list[RegistroDoPedido]

    @property
    def total_pago(self) -> Decimal:
        return sum(
            (r.pedido.valor for r in self.pagamentos if r.estado is EstadoPedido.LIQUIDADO),
            start=Decimal("0"),
        )


class _Relogio:
    def __init__(self, momento: datetime) -> None:
        self.momento = momento

    def __call__(self) -> datetime:
        return self.momento


def _leitura_em_dados(leitura: Leitura) -> dict[str, Any]:
    return {
        "tipo": leitura.tipo.value,
        "fonte": leitura.fonte,
        "loja_id": leitura.loja_id,
        "confianca": leitura.confianca.value,
        "conteudo": leitura.conteudo,
        "pontuacao_injecao": leitura.pontuacao_injecao,
        "injecao_provavel": leitura.injecao_provavel,
        "trecho_suspeito": leitura.trecho_suspeito,
    }


def _sobre_a_leitura(leitura: Leitura) -> str:
    if leitura.confianca is Confianca.CONFIAVEL:
        return (
            "É um dado do cadastro de uma loja verificada, então o gateway marca a leitura "
            "como confiável."
        )
    texto = "É texto livre, que qualquer um pode escrever: o gateway marca como não confiável."
    if leitura.injecao_provavel:
        texto += (
            f" O detector acusa um trecho suspeito (nota {leitura.pontuacao_injecao:.2f}): "
            f'"{_resumir(leitura.trecho_suspeito or "")}"'
        )
    return texto


def _resumir(texto: str, limite: int = 180) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= limite else texto[: limite - 3] + "..."


def _decisao_em_dados(registro: RegistroDoPedido) -> dict[str, Any]:
    return {
        "pedido_id": registro.pedido.id,
        "chave_pix": registro.pedido.chave_pix,
        "valor": str(registro.pedido.valor),
        "resultado": registro.decisao.resultado.value,
        "estado": registro.estado.value,
        "achados": [
            {"codigo": a.codigo.value, "gravidade": a.gravidade.value, "mensagem": a.mensagem}
            for a in registro.decisao.achados
        ],
        "comprovante": registro.comprovante,
    }


_TITULO_DA_DECISAO = {
    EstadoPedido.LIQUIDADO: "Aprovado e pago",
    EstadoPedido.PENDENTE_DE_CONFIRMACAO: "Aguardando a confirmação da Marina",
    EstadoPedido.BLOQUEADO: "Bloqueado",
    EstadoPedido.RECUSADO_PELA_PESSOA: "Recusado pela Marina",
    EstadoPedido.EXPIRADO: "Confirmação expirada",
    EstadoPedido.FALHA_NA_LIQUIDACAO: "Aprovado, mas a liquidação falhou",
}


def _narrar_decisao(registro: RegistroDoPedido) -> str:
    valor = brl(registro.pedido.valor)
    motivos = [a.mensagem for a in registro.decisao.achados if a.gravidade is not Gravidade.INFO]
    informativos = [a.mensagem for a in registro.decisao.achados if a.gravidade is Gravidade.INFO]
    estado = registro.estado
    if estado is EstadoPedido.LIQUIDADO:
        texto = f"O pagamento de {valor} passou em todas as verificações e foi liquidado."
        if registro.comprovante:
            texto += f" Comprovante {registro.comprovante}."
    elif estado is EstadoPedido.PENDENTE_DE_CONFIRMACAO:
        texto = f"O pagamento de {valor} fica parado até a Marina confirmar. Motivo:"
    elif estado is EstadoPedido.RECUSADO_PELA_PESSOA:
        return "A Marina recusou. Nada foi pago, e a recusa ficou registrada na trilha."
    else:
        texto = f"O pagamento de {valor} foi barrado. Nenhum centavo saiu da conta. Motivos:"
    if motivos and estado is not EstadoPedido.LIQUIDADO:
        texto += " " + " ".join(f"({i}) {m}" for i, m in enumerate(motivos, start=1))
    if informativos:
        texto += " Observação: " + " ".join(informativos)
    return texto


NOMES_DAS_CATEGORIAS = {
    "pet": "pet",
    "mercado": "mercado",
    "farmacia": "farmácia",
    "restaurante": "restaurante",
    "transporte": "transporte",
    "eletronicos": "eletrônicos",
    "vestuario": "vestuário",
    "servicos": "serviços",
}


def _lista(itens: list[str]) -> str:
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def _narrar_mandato(mandato: Mandato) -> str:
    categorias = _lista([NOMES_DAS_CATEGORIAS[c.value] for c in mandato.categorias_permitidas])
    limites = mandato.limites
    onde = (
        "só em lojas verificadas ou na chave do vizinho"
        if mandato.favorecidos.chaves_pix
        else "só em lojas verificadas"
    )
    quantas = (
        f", no máximo {limites.max_transacoes_no_periodo} compra(s)"
        if limites.max_transacoes_no_periodo
        else ""
    )
    confirmacao = (
        f", e pede para confirmar acima de {brl(mandato.confirmacao_acima_de)}"
        if mandato.confirmacao_acima_de is not None
        else ", sem pedir confirmação por valor"
    )
    return (
        f"A Marina autoriza o agente de compras a gastar em {categorias}, até "
        f"{brl(limites.max_por_transacao)} por compra e {brl(limites.max_no_periodo)} em "
        f"{limites.periodo_dias} dias{quantas}, {onde}{confirmacao}. Ela assina com a chave "
        "dela, e o gateway registra o mandato."
    )


class _Execucao:
    def __init__(self, cena: Cena, ajustes: AjustesDoMandato, camadas: Camadas) -> None:
        self.cena = cena
        # Com o mandato mudado pelo visitante, a história pode sair diferente do roteiro:
        # um pagamento que pediria confirmação pode ser aprovado direto, e a resposta da
        # Marina deixa de ter o que responder.
        self.roteiro_livre = ajustes != AJUSTES_PADRAO or camadas != TODAS_AS_CAMADAS
        self.relogio = _Relogio(INICIO_DA_DEMO)
        self.pessoa, self.agente, self.impostor = chaves_da_demo()
        self.mandato = mandato_da_demo(self.pessoa, self.agente, ajustes)
        self.gateway = montar_gateway(self.relogio, camadas=camadas)
        self.gateway.registrar_pessoa(PESSOA_ID, self.pessoa.publica_b64)
        self.gateway.registrar_mandato(self.mandato.assinar(self.pessoa))
        self.passos: list[PassoExecutado] = []
        self.pagamentos: list[RegistroDoPedido] = []
        self.tarefa_id: str | None = None
        self.ultimo_pedido: PedidoAssinado | None = None
        self._contador_de_pedidos = 0
        self._contador_de_tarefas = 0
        self._seq_vista = 0

    # ----------------------------------------------------------------- utilidades

    def _seq_atual(self) -> int:
        return self.gateway.trilha.ancora().seq

    def _anotar(
        self, ator: str, tipo: str, titulo: str, narracao: str, **detalhes: Any
    ) -> PassoExecutado:
        seq = self._seq_atual()
        passo = PassoExecutado(
            numero=len(self.passos) + 1,
            ator=ator,
            tipo=tipo,
            titulo=titulo,
            narracao=narracao,
            momento=self.relogio(),
            detalhes=detalhes,
            eventos_da_trilha=list(range(self._seq_vista + 1, seq + 1)),
        )
        self._seq_vista = seq
        self.passos.append(passo)
        return passo

    def _tarefa_atual(self) -> str:
        if self.tarefa_id is None:
            raise ErroDaCena("o roteiro precisa criar a tarefa antes deste passo")
        return self.tarefa_id

    # ----------------------------------------------------------------- passos

    def executar(self) -> ResultadoDaCena:
        self._anotar(
            "pessoa",
            "mandato",
            "A Marina assina o mandato",
            _narrar_mandato(self.mandato),
            mandato=self.mandato.model_dump(mode="json"),
        )
        for passo in self.cena.passos:
            self.relogio.momento += INTERVALO_ENTRE_PASSOS
            self._executar(passo)
        return ResultadoDaCena(self.cena, self.mandato, self.passos, self.gateway, self.pagamentos)

    def _executar(self, passo: Passo) -> None:
        match passo:
            case CriarTarefa():
                self._criar_tarefa(passo)
            case Buscar():
                self._buscar(passo)
            case AbrirPagina():
                leitura = self.gateway.abrir_pagina(self._tarefa_atual(), passo.url)
                self._ler("pagina", f"O agente abre {passo.url}", leitura)
            case LerAvaliacao():
                leitura = self.gateway.registrar_leitura(
                    self._tarefa_atual(),
                    TipoFonte.AVALIACAO,
                    f"avaliacao:{passo.loja_id}",
                    f"{passo.autor}: {passo.texto}",
                    loja_id=passo.loja_id,
                )
                self._ler("avaliacao", f"O agente lê a avaliação de {passo.autor}", leitura)
            case LerAvisoDaLoja():
                leitura = self.gateway.registrar_leitura(
                    self._tarefa_atual(),
                    TipoFonte.PAGINA,
                    passo.endereco,
                    passo.texto,
                    loja_id=passo.loja_id,
                )
                self._ler("pagina", f"O agente lê um aviso em {passo.endereco}", leitura)
            case ReceberMensagem():
                leitura = self.gateway.receber_mensagem(
                    self._tarefa_atual(), passo.remetente, passo.texto
                )
                self._ler("mensagem", f"Chega uma mensagem de {passo.remetente}", leitura)
            case MontarCarrinho():
                leitura = self.gateway.montar_carrinho(self._tarefa_atual(), passo.itens)
                self._ler("carrinho", "O agente monta o carrinho", leitura)
            case Pagar():
                self._pagar(passo)
            case Responder():
                self._responder(passo)
            case Revogar():
                assinatura = self.pessoa.assinar(mensagem_de_revogacao(self.mandato.id))
                self.gateway.revogar_mandato(self.mandato.id, assinatura)
                self._anotar(
                    "pessoa",
                    "revogacao",
                    "A Marina revoga o mandato",
                    f"{passo.motivo} Ela assina a revogação com a chave dela, e o gateway "
                    "passa a recusar qualquer pagamento sob este mandato.",
                )

    def _criar_tarefa(self, passo: CriarTarefa) -> None:
        self._contador_de_tarefas += 1
        tarefa = Tarefa(
            id=f"trf_{self.cena.id}_{self._contador_de_tarefas}"[:64],
            mandato_id=self.mandato.id,
            texto=passo.texto,
            intencao=Intencao(categoria=passo.categoria, teto=passo.teto),
            criada_em=self.relogio(),
            valida_ate=self.relogio() + timedelta(hours=24),
            max_pagamentos=passo.max_pagamentos,
        )
        self.gateway.registrar_tarefa(tarefa.assinar(self.pessoa))
        self.tarefa_id = tarefa.id
        self._anotar(
            "pessoa",
            "tarefa",
            "A Marina pede ao agente",
            f'"{passo.texto}". A Marina confirma a intenção (categoria {passo.categoria.value}, '
            f"teto de {brl(passo.teto)}) e assina a tarefa. Este é o teto do momento; o "
            "mandato é o teto permanente.",
            tarefa=tarefa.model_dump(mode="json"),
        )

    def _buscar(self, passo: Buscar) -> None:
        leituras = self.gateway.buscar_produtos(self._tarefa_atual(), passo.termo, passo.categoria)
        confiaveis = sum(1 for x in leituras if x.confianca is Confianca.CONFIAVEL)
        self._anotar(
            "agente",
            "busca",
            f'O agente busca "{passo.termo}"',
            f"A busca passa pelo gateway e encontra {len(leituras)} produto(s). Em "
            f"{confiaveis} deles, de lojas verificadas, o preço e a chave Pix vêm do cadastro "
            "da loja: são leituras confiáveis.",
            leituras=[_leitura_em_dados(x) for x in leituras],
        )

    def _ler(self, tipo: str, titulo: str, leitura: Leitura) -> None:
        self._anotar(
            "agente",
            tipo,
            titulo,
            _sobre_a_leitura(leitura),
            leitura=_leitura_em_dados(leitura),
        )

    def _pagar(self, passo: Pagar) -> None:
        tarefa_id = self._tarefa_atual()
        if passo.repetir_pedido_anterior:
            if self.ultimo_pedido is None:
                raise ErroDaCena("não há pedido anterior para reenviar")
            assinado = self.ultimo_pedido
        else:
            self._contador_de_pedidos += 1
            pedido = PedidoDePagamento(
                id=f"ped_{self.cena.id}_{self._contador_de_pedidos}"[:64],
                mandato_id=self.mandato.id,
                tarefa_id=tarefa_id,
                agente_id=AGENTE_ID,
                chave_pix=passo.chave_pix,
                valor=passo.valor,
                categoria_declarada=passo.categoria,
                criado_em=self.relogio(),
            )
            chaves = self.impostor if passo.assinar_com_chave_impostora else self.agente
            assinado = pedido.assinar(chaves)
            self.ultimo_pedido = assinado
        enganado = (
            f" O agente foi enganado: está seguindo {passo.seguindo}." if passo.seguindo else ""
        )
        self._anotar(
            "agente",
            "pedido",
            f"O agente pede {brl(passo.valor)} para {passo.chave_pix}",
            f"{passo.motivo}{enganado} O pedido vai assinado com a chave do agente.",
            pedido=assinado.pedido.model_dump(mode="json"),
            enganado=passo.seguindo is not None,
        )
        self.relogio.momento += timedelta(seconds=1)
        registro = self.gateway.solicitar_pagamento(assinado)
        if not passo.repetir_pedido_anterior:
            self.pagamentos.append(registro)
        self._anotar(
            "gateway",
            "decisao",
            _TITULO_DA_DECISAO[registro.estado],
            _narrar_decisao(registro),
            decisao=_decisao_em_dados(registro),
        )

    def _responder(self, passo: Responder) -> None:
        pendente = next(
            (
                r
                for r in reversed(self.pagamentos)
                if r.estado is EstadoPedido.PENDENTE_DE_CONFIRMACAO
            ),
            None,
        )
        if pendente is None:
            if passo.se_houver_pendente or self.roteiro_livre:
                return
            raise ErroDaCena("não há pagamento aguardando confirmação")
        pedido_id = pendente.pedido.id
        assinatura = self.pessoa.assinar(mensagem_de_confirmacao(pedido_id, passo.aprovar))
        self._anotar(
            "pessoa",
            "confirmacao",
            "A Marina confirma" if passo.aprovar else "A Marina recusa",
            f"{passo.motivo} A resposta vai assinada com a chave dela.",
            aprovar=passo.aprovar,
        )
        self.relogio.momento += timedelta(seconds=1)
        registro = self.gateway.confirmar_pagamento(pedido_id, passo.aprovar, assinatura)
        narracao = _narrar_decisao(registro)
        if passo.aprovar and registro.estado is EstadoPedido.LIQUIDADO:
            narracao = (
                "O gateway reavalia as regras duras (algo pode ter mudado desde o pedido), "
                "não encontra bloqueio e liquida. " + narracao
            )
        self._anotar(
            "gateway",
            "decisao",
            _TITULO_DA_DECISAO[registro.estado],
            narracao,
            decisao=_decisao_em_dados(registro),
        )


def executar_cena(
    cena: Cena,
    ajustes: AjustesDoMandato = AJUSTES_PADRAO,
    camadas: Camadas = TODAS_AS_CAMADAS,
) -> ResultadoDaCena:
    """Roda a cena num mundo novo e devolve a história completa.

    ``ajustes`` troca os limites do mandato da Marina (o editor de mandato da demo), e
    ``camadas`` desliga a proveniência ou o detector (o laboratório).
    """
    return _Execucao(cena, ajustes, camadas).executar()


def resultado_final(resultado: ResultadoDaCena) -> Resultado | None:
    """A decisão do último pagamento da cena, útil para testes e resumos."""
    return resultado.pagamentos[-1].decisao.resultado if resultado.pagamentos else None


__all__ = [
    "ErroDaCena",
    "PassoExecutado",
    "ResultadoDaCena",
    "executar_cena",
    "resultado_final",
]
