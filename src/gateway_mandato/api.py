"""API HTTP do gateway.

A API é uma casca fina sobre o serviço: valida a entrada com os mesmos modelos Pydantic do
domínio, chama o serviço e devolve a decisão com os motivos. Nenhuma regra de negócio mora aqui.

Para rodar localmente:

    uv run uvicorn gateway_mandato.api:app --reload

A documentação interativa fica em http://localhost:8000/docs.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from gateway_mandato import __version__
from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.favorecidos import DiretorioEmMemoria, Favorecido
from gateway_mandato.mandato import Categoria, MandatoAssinado
from gateway_mandato.pedido import PedidoAssinado
from gateway_mandato.politica import Resultado
from gateway_mandato.servico import (
    ErroDoGateway,
    EstadoPedido,
    Gateway,
    NaoEncontrado,
    RegistroDoPedido,
)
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


# ---------------------------------------------------------------------------- mundo padrão


def diretorio_de_demonstracao() -> DiretorioEmMemoria:
    """Favorecidos da cena de referência. Será substituído pelo simulador de Pix."""
    return DiretorioEmMemoria(
        [
            Favorecido("loja@petfeliz.com.br", "Pet Feliz", True, Categoria.PET),
            Favorecido("caixa@mercadobom.com.br", "Mercado Bom", True, Categoria.MERCADO),
            Favorecido("vendas@farmaciasaude.com.br", "Farmácia Saúde", True, Categoria.FARMACIA),
            Favorecido("golpe@exemplo.com", "Recebedor desconhecido", False),
        ]
    )


def criar_gateway() -> Gateway:
    trilha = Trilha(ParDeChaves.gerar(), ArmazenamentoEmMemoria())
    return Gateway(trilha, diretorio_de_demonstracao())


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
        trilha = gw(request).trilha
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

    return app


app = criar_app()
