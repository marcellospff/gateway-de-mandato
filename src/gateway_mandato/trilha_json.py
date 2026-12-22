"""A trilha em JSON, do jeito que a API entrega e o verificador do navegador confere."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from gateway_mandato.trilha import Trilha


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


def trilha_em_resposta(trilha: Trilha) -> RespostaDaTrilha:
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
