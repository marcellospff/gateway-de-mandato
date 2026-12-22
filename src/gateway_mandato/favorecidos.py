"""Contrato com o diretório de chaves Pix.

O gateway não sabe de onde vêm os dados do favorecido: pode ser o simulador, um diretório real
ou um dublê de teste. Ele só exige um objeto que resolva uma chave nestes campos. Qualquer
implementação com os mesmos atributos serve (tipagem estrutural).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from gateway_mandato.mandato import Categoria


class FavorecidoResolvido(Protocol):
    @property
    def chave(self) -> str: ...
    @property
    def nome(self) -> str: ...
    @property
    def loja_verificada(self) -> bool: ...
    @property
    def categoria(self) -> Categoria | None: ...


class DiretorioDeChaves(Protocol):
    def resolver(self, chave: str) -> FavorecidoResolvido | None: ...


@dataclass(frozen=True)
class Favorecido:
    chave: str
    nome: str
    loja_verificada: bool
    categoria: Categoria | None = None


class DiretorioEmMemoria:
    """Implementação mínima, usada em testes e até o simulador completo existir."""

    def __init__(self, favorecidos: list[Favorecido] | None = None) -> None:
        self._por_chave = {f.chave: f for f in favorecidos or []}

    def resolver(self, chave: str) -> Favorecido | None:
        return self._por_chave.get(chave)
