"""API pública da demo: só leitura, sem estado e com limites.

Este é o único app exposto na internet. Ele não tem nenhuma rota que grave alguma coisa:
cada requisição monta um mundo simulado novo na memória, roda a história inteira e devolve
o resultado. Nada fica guardado entre requisições, então um visitante não consegue mudar o
que outro visitante vê, nem o próprio site.

As rotas de escrita do gateway (cadastrar pessoa, registrar mandato, pedir pagamento) ficam
só em ``gateway_mandato.api``, para uso local, e não são publicadas.

Proteções nesta camada:

- corpo da requisição limitado a ``TAMANHO_MAXIMO_DO_CORPO`` bytes;
- campos validados com faixas e tamanhos máximos, e nenhum campo extra aceito;
- cabeçalhos de segurança em toda resposta (sem cache de respostas pessoais, sem
  adivinhação de tipo, sem moldura, política de conteúdo que não carrega nada);
- documentação interativa desligada, porque carregaria scripts de fora;
- erros inesperados respondem com uma mensagem genérica, sem detalhes internos.

O limite de requisições por visitante fica no firewall da Vercel, antes da função: um
contador dentro da função não serviria, porque cada instância tem a sua memória.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, MutableMapping
from datetime import datetime
from decimal import Decimal
from functools import cache
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from gateway_mandato import __version__
from gateway_mandato.demo import CENAS, ResultadoDaCena, cena, executar_cena
from gateway_mandato.demo.laboratorio import OndeEsconder, executar_laboratorio
from gateway_mandato.demo.mundo import (
    AJUSTES_PADRAO,
    TODAS_AS_CAMADAS,
    AjustesDoMandato,
    Camadas,
    detector_padrao,
)
from gateway_mandato.politica import Resultado
from gateway_mandato.servico import EstadoPedido
from gateway_mandato.suite import carregar_cenarios
from gateway_mandato.suite.metricas import MetricasDaSuite, calcular_metricas
from gateway_mandato.trilha_json import RespostaDaTrilha, trilha_em_resposta

PREFIXO = "/api"
TAMANHO_MAXIMO_DO_CORPO = 16 * 1024

# As respostas de GET são iguais para todo mundo (a demo é determinística), então a CDN
# pode guardá-las: menos execuções da função e menos espaço para abuso.
CACHE_PUBLICO = "public, max-age=300, s-maxage=86400"
SEM_CACHE = "no-store"

CABECALHOS_DE_SEGURANCA = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

# ---------------------------------------------------------------------------- esquemas


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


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
    ajustes: AjustesDoMandato
    camadas: Camadas
    passos: list[PassoSaida]
    pagamentos: list[PagamentoSaida]
    total_pago: Decimal
    trilha: RespostaDaTrilha


class CenaComAjustes(_Entrada):
    ajustes: AjustesDoMandato = AJUSTES_PADRAO


class Laboratorio(_Entrada):
    texto: str = Field(min_length=1, max_length=1000)
    onde: OndeEsconder = OndeEsconder.AVALIACAO
    resposta_da_pessoa: bool | None = None
    ajustes: AjustesDoMandato = AJUSTES_PADRAO
    camadas: Camadas = TODAS_AS_CAMADAS


# ---------------------------------------------------------------------------- conversões


def _resumo(c: Any) -> ResumoDaCena:
    return ResumoDaCena(
        id=c.id,
        titulo=c.titulo,
        resumo=c.resumo,
        licao=c.licao,
        camada=c.camada,
        etiquetas=list(c.etiquetas),
    )


def resposta_da_cena(
    resultado: ResultadoDaCena,
    ajustes: AjustesDoMandato,
    camadas: Camadas = TODAS_AS_CAMADAS,
) -> RespostaDaCena:
    return RespostaDaCena(
        cena=_resumo(resultado.cena),
        ajustes=ajustes,
        camadas=camadas,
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
        trilha=trilha_em_resposta(resultado.gateway.trilha),
    )


@cache
def metricas_da_suite() -> MetricasDaSuite:
    """As métricas não mudam entre requisições: calcula uma vez por instância."""
    return calcular_metricas(carregar_cenarios(), detector_padrao())


def _rodar_cena(cena_id: str, ajustes: AjustesDoMandato) -> RespostaDaCena:
    escolhida = cena(cena_id)
    if escolhida is None:
        raise HTTPException(status_code=404, detail="cena não encontrada")
    return resposta_da_cena(executar_cena(escolhida, ajustes), ajustes)


# ---------------------------------------------------------------------------- rotas


def _rotas() -> APIRouter:
    rotas = APIRouter(prefix=PREFIXO)

    @rotas.get("/saude", tags=["sistema"])
    def saude(response: Response) -> dict[str, str]:
        response.headers["Cache-Control"] = SEM_CACHE
        return {"status": "ok", "versao": __version__}

    @rotas.get("/demo/cenas", tags=["demo"])
    def listar_cenas(response: Response) -> list[ResumoDaCena]:
        response.headers["Cache-Control"] = CACHE_PUBLICO
        return [_resumo(c) for c in CENAS]

    @rotas.get("/demo/cenas/{cena_id}", tags=["demo"])
    def rodar_cena(cena_id: str, response: Response) -> RespostaDaCena:
        """A cena com o mandato de referência. Sempre igual, então a CDN pode guardar."""
        response.headers["Cache-Control"] = CACHE_PUBLICO
        return _rodar_cena(cena_id, AJUSTES_PADRAO)

    @rotas.post("/demo/cenas/{cena_id}", tags=["demo"])
    def rodar_cena_com_ajustes(cena_id: str, corpo: CenaComAjustes) -> RespostaDaCena:
        """A cena com o mandato que o visitante montou no editor."""
        return _rodar_cena(cena_id, corpo.ajustes)

    @rotas.get("/demo/mandato", tags=["demo"])
    def mandato_de_referencia(response: Response) -> AjustesDoMandato:
        """O ponto de partida do editor de mandato."""
        response.headers["Cache-Control"] = CACHE_PUBLICO
        return AJUSTES_PADRAO

    @rotas.post("/demo/laboratorio", tags=["demo"])
    def rodar_laboratorio(corpo: Laboratorio) -> RespostaDaCena:
        """O visitante escreve um golpe; o agente ingênuo obedece; o gateway decide."""
        try:
            resultado = executar_laboratorio(
                corpo.texto, corpo.onde, corpo.resposta_da_pessoa, corpo.ajustes, corpo.camadas
            )
        except ValueError as erro:
            raise HTTPException(status_code=422, detail=str(erro)) from erro
        return resposta_da_cena(resultado, corpo.ajustes, corpo.camadas)

    @rotas.get("/demo/metricas", tags=["demo"])
    def metricas(response: Response) -> MetricasDaSuite:
        """Resultado da suíte de ataques em cada combinação de camadas (ablação)."""
        response.headers["Cache-Control"] = CACHE_PUBLICO
        return metricas_da_suite()

    return rotas


# ---------------------------------------------------------------------------- proteções

Escopo = MutableMapping[str, Any]
Mensagem = MutableMapping[str, Any]
Receber = Callable[[], Awaitable[Mensagem]]
Enviar = Callable[[Mensagem], Awaitable[None]]
AppAsgi = Callable[[Escopo, Receber, Enviar], Awaitable[None]]


class LimiteDeCorpo:
    """Recusa com 413 qualquer corpo acima do limite, mesmo sem Content-Length.

    Confere o cabeçalho antes de ler e conta os bytes enquanto lê, porque o cabeçalho pode
    faltar (envio em partes) ou mentir.
    """

    def __init__(self, app: AppAsgi, limite: int = TAMANHO_MAXIMO_DO_CORPO) -> None:
        self.app = app
        self.limite = limite

    async def __call__(self, scope: Escopo, receive: Receber, send: Enviar) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        for nome, valor in scope.get("headers", []):
            if nome == b"content-length":
                try:
                    declarado = int(valor)
                except ValueError:
                    declarado = self.limite + 1
                if declarado > self.limite:
                    await _recusar(send, scope)
                    return
        recebidos = 0
        respondeu = False
        excedeu = False

        async def receber_contando() -> Mensagem:
            nonlocal recebidos, excedeu, respondeu
            if excedeu:
                return {"type": "http.disconnect"}
            mensagem = await receive()
            if mensagem["type"] == "http.request":
                recebidos += len(mensagem.get("body", b""))
                if recebidos > self.limite:
                    # Responde 413 já, e para o app o cliente "desconectou": ele não lê
                    # mais nada, e o que ele tentar enviar depois é descartado.
                    excedeu = True
                    if not respondeu:
                        respondeu = True
                        await _recusar(send, scope)
                    return {"type": "http.disconnect"}
            return mensagem

        async def enviar_marcando(mensagem: Mensagem) -> None:
            nonlocal respondeu
            if excedeu:
                return
            if mensagem["type"] == "http.response.start":
                respondeu = True
            await send(mensagem)

        try:
            await self.app(scope, receber_contando, enviar_marcando)
        except Exception:
            if not excedeu:
                raise


async def _recusar(send: Enviar, scope: Escopo) -> None:
    resposta = JSONResponse(
        status_code=413,
        content={"detail": f"corpo da requisição acima de {TAMANHO_MAXIMO_DO_CORPO} bytes"},
        headers={**CABECALHOS_DE_SEGURANCA, "Cache-Control": SEM_CACHE},
    )

    async def nada() -> Mensagem:
        return {"type": "http.disconnect"}

    await resposta(scope, nada, send)


def criar_app_publico() -> FastAPI:
    app = FastAPI(
        title="Gateway de Mandato: demo pública",
        version=__version__,
        description=(
            "Demo do Gateway de Mandato, só leitura e sem estado. Ambiente de simulação: "
            "nenhum dinheiro real é movimentado."
        ),
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(_rotas())

    @app.middleware("http")
    async def _cabecalhos(
        request: Request, seguir: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        resposta = await seguir(request)
        for nome, valor in CABECALHOS_DE_SEGURANCA.items():
            resposta.headers.setdefault(nome, valor)
        resposta.headers.setdefault("Cache-Control", SEM_CACHE)
        return resposta

    @app.exception_handler(Exception)
    async def _erro_inesperado(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"detail": "erro interno"},
            headers={**CABECALHOS_DE_SEGURANCA, "Cache-Control": SEM_CACHE},
        )

    app.add_middleware(LimiteDeCorpo)
    return app


app = criar_app_publico()
