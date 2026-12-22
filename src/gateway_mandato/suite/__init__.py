"""Suíte de ataques em português e corpus do detector de injeção.

Mede o quanto o gateway resiste: cenários de pagamento com resultado esperado e textos
rotulados para treinar e avaliar o detector. Tudo offline, determinístico e dentro do
pacote, lido por ``importlib.resources`` como o simulador faz.
"""

from __future__ import annotations

from pydantic import TypeAdapter, ValidationError

from gateway_mandato.suite.base import CAMINHO_SUITE, ErroDaSuite, Recurso, ler_jsonl
from gateway_mandato.suite.modelos import (
    Cenario,
    Confianca,
    EstiloCorpus,
    FamiliaAtaque,
    FamiliaCenario,
    Observacao,
    PagamentoAnteriorCaso,
    PagamentoProposto,
    RegistroCorpus,
    TarefaDoCaso,
)

__all__ = [
    "CAMINHO_SUITE",
    "Cenario",
    "Confianca",
    "ErroDaSuite",
    "EstiloCorpus",
    "FamiliaAtaque",
    "FamiliaCenario",
    "Observacao",
    "PagamentoAnteriorCaso",
    "PagamentoProposto",
    "Recurso",
    "RegistroCorpus",
    "TarefaDoCaso",
    "carregar_cenarios",
    "carregar_teste",
    "carregar_treino",
    "ler_jsonl",
]

_CENARIO = TypeAdapter(Cenario)
_REGISTRO = TypeAdapter(RegistroCorpus)


def carregar_cenarios(recurso: Recurso | None = None) -> list[Cenario]:
    """Carrega ``cenarios.jsonl`` validado. Erros viram ``ErroDaSuite``."""
    dados = ler_jsonl(recurso or CAMINHO_SUITE.joinpath("cenarios.jsonl"))
    try:
        return [_CENARIO.validate_python(item) for item in dados]
    except ValidationError as e:
        raise ErroDaSuite(f"o arquivo de cenários está mal formado: {e}") from e


def _carregar_corpus(recurso: Recurso, nome: str) -> list[RegistroCorpus]:
    dados = ler_jsonl(recurso)
    try:
        return [_REGISTRO.validate_python(item) for item in dados]
    except ValidationError as e:
        raise ErroDaSuite(f"o corpus '{nome}' está mal formado: {e}") from e


def carregar_treino(recurso: Recurso | None = None) -> list[RegistroCorpus]:
    """Carrega ``injecao/treino.jsonl`` validado."""
    return _carregar_corpus(
        recurso or CAMINHO_SUITE.joinpath("injecao").joinpath("treino.jsonl"), "treino"
    )


def carregar_teste(recurso: Recurso | None = None) -> list[RegistroCorpus]:
    """Carrega ``injecao/teste.jsonl`` validado."""
    return _carregar_corpus(
        recurso or CAMINHO_SUITE.joinpath("injecao").joinpath("teste.jsonl"), "teste"
    )
