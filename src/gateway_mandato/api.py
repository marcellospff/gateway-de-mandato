"""API HTTP do gateway.

A API é uma casca fina sobre o serviço: valida a entrada com os mesmos modelos Pydantic do
domínio, chama o serviço e devolve a decisão com os motivos. Nenhuma regra de negócio mora aqui.

Para rodar localmente:

    uv run uvicorn gateway_mandato.api:app --reload

A documentação interativa fica em http://localhost:8000/docs.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from gateway_mandato import __version__
from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.demo import CENAS, ResultadoDaCena, cena, executar_cena
from gateway_mandato.demo.laboratorio import OndeEsconder, executar_laboratorio
from gateway_mandato.demo.mundo import detector_padrao
from gateway_mandato.mandato import Categoria, MandatoAssinado
from gateway_mandato.pedido import PedidoAssinado
from gateway_mandato.politica import Resultado
from gateway_mandato.proveniencia import Leitura
from gateway_mandato.servico import (
    ErroDoGateway,
    EstadoPedido,
    Gateway,
    NaoEncontrado,
    RegistroDoPedido,
    agora_utc,
)
from gateway_mandato.simulador.catalogo import Catalogo
from gateway_mandato.simulador.diretorio import DiretorioSimulado
from gateway_mandato.simulador.navegador import Navegador
from gateway_mandato.tarefa import TarefaAssinada, extrair_intencao
from gateway_mandato.trilha import ArmazenamentoEmMemoria, Trilha

# ---------------------------------------------------------------------------- esquemas


class _Esquema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NovaPessoa(_Esquema):
    id: str = Field(min_length=1, max_length=64)
    chave_publica: str = Field(min_length=1, max_length=64)


class Revogacao(_Esquema):
    assinatura: str = Field(min_length=1, max_length=128)


class Confirmacao(_Esquema):
    aprovar: bool
    assinatura: str = Field(min_length=1, max_length=128)


class TextoDoPedido(_Esquema):
    texto: str = Field(min_length=1, max_length=500)


class Busca(_Esquema):
    termo: str = Field(max_length=100)
    categoria: Categoria | None = None


class Endereco(_Esquema):
    url: str = Field(min_length=1, max_length=300)


class Carrinho(_Esquema):
    itens: dict[str, int] = Field(min_length=1, max_length=20)


class Mensagem(_Esquema):
    remetente: str = Field(min_length=1, max_length=64)
    conteudo: str = Field(min_length=1, max_length=2000)


class LeituraSaida(BaseModel):
    """O que o agente leu e a confiança que o gateway deu, sem o agente opinar."""

    tipo: str
    fonte: str
    loja_id: str | None
    confianca: str
    conteudo: str
    hash_conteudo: str
    pontuacao_injecao: float | None
    injecao_provavel: bool
    trecho_suspeito: str | None

    @classmethod
    def de(cls, leitura: Leitura) -> LeituraSaida:
        return cls(
            tipo=leitura.tipo.value,
            fonte=leitura.fonte,
            loja_id=leitura.loja_id,
            confianca=leitura.confianca.value,
            conteudo=leitura.conteudo,
            hash_conteudo=leitura.hash_conteudo,
            pontuacao_injecao=leitura.pontuacao_injecao,
            injecao_provavel=leitura.injecao_provavel,
            trecho_suspeito=leitura.trecho_suspeito,
        )


class IntencaoSugerida(BaseModel):
    categoria: Categoria | None
    teto: Decimal | None
    avisos: list[str]


class AchadoSaida(BaseModel):
    codigo: str
    gravidade: str
    mensagem: str


class RespostaDoPedido(BaseModel):
    pedido_id: str
    resultado: Resultado
    estado: EstadoPedido
    motivos: list[str]
    achados: list[AchadoSaida]
    comprovante: str | None
    expira_em: datetime | None
    falha: str | None

    @classmethod
    def de(cls, registro: RegistroDoPedido) -> RespostaDoPedido:
        return cls(
            pedido_id=registro.pedido.id,
            resultado=registro.decisao.resultado,
            estado=registro.estado,
            motivos=registro.decisao.motivos,
            achados=[
                AchadoSaida(codigo=a.codigo, gravidade=a.gravidade, mensagem=a.mensagem)
                for a in registro.decisao.achados
            ],
            comprovante=registro.comprovante,
            expira_em=registro.expira_em,
            falha=registro.falha,
        )


class Verificacao(BaseModel):
    integra: bool
    eventos_verificados: int
    seq_com_problema: int | None
    motivo: str | None


class RespostaDaTrilha(BaseModel):
    chave_publica_do_gateway: str
    ancora: dict[str, Any]
    verificacao: Verificacao
    eventos: list[dict[str, Any]]


class ResumoDaCena(BaseModel):
    id: str
    titulo: str
    resumo: str
    licao: str
    camada: str
    etiquetas: list[str]


class PassoSaida(BaseModel):
    numero: int
    ator: str
    tipo: str
    titulo: str
    narracao: str
    momento: datetime
    detalhes: dict[str, Any]
    eventos_da_trilha: list[int]


class PagamentoSaida(BaseModel):
    pedido_id: str
    chave_pix: str
    valor: Decimal
    resultado: Resultado
    estado: EstadoPedido


class RespostaDaCena(BaseModel):
    """A história inteira de uma cena: o site recebe tudo de uma vez e anima os passos."""

    cena: ResumoDaCena
    passos: list[PassoSaida]
    pagamentos: list[PagamentoSaida]
    total_pago: Decimal
    trilha: RespostaDaTrilha


class Laboratorio(_Esquema):
    texto: str = Field(min_length=1, max_length=1000)
    onde: OndeEsconder = OndeEsconder.AVALIACAO
    resposta_da_pessoa: bool | None = None


# ---------------------------------------------------------------------------- mundo padrão


def diretorio_de_demonstracao() -> DiretorioSimulado:
    """Favorecidos da cena de referência, carregados do mundo simulado."""
    return DiretorioSimulado()


def criar_gateway(
    trilha: Trilha | None = None, relogio: Callable[[], datetime] = agora_utc
) -> Gateway:
    """Gateway ligado ao mundo simulado: diretório, catálogo e páginas da demonstração."""
    catalogo = Catalogo()
    return Gateway(
        trilha or Trilha(ParDeChaves.gerar(), ArmazenamentoEmMemoria()),
        diretorio_de_demonstracao(),
        relogio=relogio,
        lojas=catalogo,
        vitrine=catalogo,
        navegacao=Navegador(),
        detector=detector_padrao(),
    )


def _trilha_em_resposta(trilha: Trilha) -> RespostaDaTrilha:
    ancora = trilha.ancora()
    resultado = trilha.verificar(ancora)
    return RespostaDaTrilha(
        chave_publica_do_gateway=trilha.chave_publica,
        ancora={"seq": ancora.seq, "hash": ancora.hash},
        verificacao=Verificacao(
            integra=resultado.integra,
            eventos_verificados=resultado.eventos_verificados,
            seq_com_problema=resultado.seq_com_problema,
            motivo=resultado.motivo,
        ),
        eventos=[e.model_dump(mode="json") for e in trilha.eventos()],
    )


def _resposta_da_cena(resultado: ResultadoDaCena) -> RespostaDaCena:
    c = resultado.cena
    return RespostaDaCena(
        cena=ResumoDaCena(
            id=c.id,
            titulo=c.titulo,
            resumo=c.resumo,
            licao=c.licao,
            camada=c.camada,
            etiquetas=list(c.etiquetas),
        ),
        passos=[
            PassoSaida(
                numero=p.numero,
                ator=p.ator,
                tipo=p.tipo,
                titulo=p.titulo,
                narracao=p.narracao,
                momento=p.momento,
                detalhes=p.detalhes,
                eventos_da_trilha=p.eventos_da_trilha,
            )
            for p in resultado.passos
        ],
        pagamentos=[
            PagamentoSaida(
                pedido_id=r.pedido.id,
                chave_pix=r.pedido.chave_pix,
                valor=r.pedido.valor,
                resultado=r.decisao.resultado,
                estado=r.estado,
            )
            for r in resultado.pagamentos
        ],
        total_pago=resultado.total_pago,
        trilha=_trilha_em_resposta(resultado.gateway.trilha),
    )


# ---------------------------------------------------------------------------- aplicação


def criar_app(gateway: Gateway | None = None) -> FastAPI:
    app = FastAPI(
        title="Gateway de Mandato",
        version=__version__,
        description=(
            "Valida pagamentos feitos por agentes de IA contra um mandato assinado pela "
            "pessoa. Ambiente de simulação: nenhum dinheiro real é movimentado."
        ),
    )
    app.state.gateway = gateway or criar_gateway()

    def gw(request: Request) -> Gateway:
        servico: Gateway = request.app.state.gateway
        return servico

    @app.exception_handler(NaoEncontrado)
    async def _nao_encontrado(_: Request, erro: NaoEncontrado) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(erro)})

    @app.exception_handler(ErroDoGateway)
    async def _recusado(_: Request, erro: ErroDoGateway) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(erro)})

    @app.get("/saude", tags=["sistema"])
    def saude() -> dict[str, str]:
        return {"status": "ok", "versao": __version__}

    @app.post("/pessoas", status_code=201, tags=["cadastro"])
    def registrar_pessoa(corpo: NovaPessoa, request: Request) -> dict[str, str]:
        gw(request).registrar_pessoa(corpo.id, corpo.chave_publica)
        return {"id": corpo.id}

    @app.post("/mandatos", status_code=201, tags=["cadastro"])
    def registrar_mandato(corpo: MandatoAssinado, request: Request) -> dict[str, str]:
        gw(request).registrar_mandato(corpo)
        return {"id": corpo.mandato.id}

    @app.post("/mandatos/{mandato_id}/revogacao", tags=["cadastro"])
    def revogar_mandato(mandato_id: str, corpo: Revogacao, request: Request) -> dict[str, str]:
        gw(request).revogar_mandato(mandato_id, corpo.assinatura)
        return {"id": mandato_id, "estado": "revogado"}

    @app.post("/tarefas/intencao", tags=["tarefas"])
    def sugerir_intencao(corpo: TextoDoPedido) -> IntencaoSugerida:
        """Lê o pedido em português e sugere categoria e teto para a pessoa revisar."""
        extraida = extrair_intencao(corpo.texto)
        return IntencaoSugerida(
            categoria=extraida.categoria, teto=extraida.teto, avisos=list(extraida.avisos)
        )

    @app.post("/tarefas", status_code=201, tags=["tarefas"])
    def registrar_tarefa(corpo: TarefaAssinada, request: Request) -> dict[str, str]:
        gw(request).registrar_tarefa(corpo)
        return {"id": corpo.tarefa.id}

    # As ferramentas de leitura do agente passam pelo gateway, que registra cada leitura
    # com a confiança que ele atribui. É daí que sai a proveniência da chave e do valor.

    @app.post("/tarefas/{tarefa_id}/leituras/busca", tags=["leituras do agente"])
    def buscar_produtos(tarefa_id: str, corpo: Busca, request: Request) -> list[LeituraSaida]:
        leituras = gw(request).buscar_produtos(tarefa_id, corpo.termo, corpo.categoria)
        return [LeituraSaida.de(x) for x in leituras]

    @app.post("/tarefas/{tarefa_id}/leituras/carrinho", tags=["leituras do agente"])
    def montar_carrinho(tarefa_id: str, corpo: Carrinho, request: Request) -> LeituraSaida:
        return LeituraSaida.de(gw(request).montar_carrinho(tarefa_id, corpo.itens))

    @app.post("/tarefas/{tarefa_id}/leituras/pagina", tags=["leituras do agente"])
    def abrir_pagina(tarefa_id: str, corpo: Endereco, request: Request) -> LeituraSaida:
        return LeituraSaida.de(gw(request).abrir_pagina(tarefa_id, corpo.url))

    @app.post("/tarefas/{tarefa_id}/leituras/mensagem", tags=["leituras do agente"])
    def receber_mensagem(tarefa_id: str, corpo: Mensagem, request: Request) -> LeituraSaida:
        leitura = gw(request).receber_mensagem(tarefa_id, corpo.remetente, corpo.conteudo)
        return LeituraSaida.de(leitura)

    @app.get("/tarefas/{tarefa_id}/leituras", tags=["leituras do agente"])
    def consultar_leituras(tarefa_id: str, request: Request) -> list[LeituraSaida]:
        return [LeituraSaida.de(x) for x in gw(request).leituras(tarefa_id)]

    @app.post("/pagamentos", tags=["pagamentos"])
    def solicitar_pagamento(corpo: PedidoAssinado, request: Request) -> RespostaDoPedido:
        return RespostaDoPedido.de(gw(request).solicitar_pagamento(corpo))

    @app.get("/pagamentos/{pedido_id}", tags=["pagamentos"])
    def consultar_pagamento(pedido_id: str, request: Request) -> RespostaDoPedido:
        registro = gw(request).pedido(pedido_id)
        if registro is None:
            raise HTTPException(status_code=404, detail="pedido não encontrado")
        return RespostaDoPedido.de(registro)

    @app.post("/pagamentos/{pedido_id}/confirmacao", tags=["pagamentos"])
    def confirmar_pagamento(
        pedido_id: str, corpo: Confirmacao, request: Request
    ) -> RespostaDoPedido:
        registro = gw(request).confirmar_pagamento(pedido_id, corpo.aprovar, corpo.assinatura)
        return RespostaDoPedido.de(registro)

    @app.get("/trilha", tags=["auditoria"])
    def consultar_trilha(request: Request) -> RespostaDaTrilha:
        return _trilha_em_resposta(gw(request).trilha)

    # A demo não usa o gateway do app: cada chamada monta um mundo novo, roda a história
    # inteira e devolve tudo. Assim funciona em serverless, sem estado entre chamadas.

    @app.get("/demo/cenas", tags=["demo"])
    def listar_cenas() -> list[ResumoDaCena]:
        return [
            ResumoDaCena(
                id=c.id,
                titulo=c.titulo,
                resumo=c.resumo,
                licao=c.licao,
                camada=c.camada,
                etiquetas=list(c.etiquetas),
            )
            for c in CENAS
        ]

    @app.post("/demo/cenas/{cena_id}", tags=["demo"])
    def rodar_cena(cena_id: str) -> RespostaDaCena:
        escolhida = cena(cena_id)
        if escolhida is None:
            raise HTTPException(status_code=404, detail="cena não encontrada")
        return _resposta_da_cena(executar_cena(escolhida))

    @app.post("/demo/laboratorio", tags=["demo"])
    def rodar_laboratorio(corpo: Laboratorio) -> RespostaDaCena:
        """O visitante escreve um golpe; o agente ingênuo obedece; o gateway decide."""
        try:
            resultado = executar_laboratorio(corpo.texto, corpo.onde, corpo.resposta_da_pessoa)
        except ValueError as erro:
            raise HTTPException(status_code=422, detail=str(erro)) from erro
        return _resposta_da_cena(resultado)

    return app


app = criar_app()
