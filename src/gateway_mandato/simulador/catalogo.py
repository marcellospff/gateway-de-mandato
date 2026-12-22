"""Lojas e catálogo do mundo simulado, carregados de ``dados/lojas.json`` no pacote."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from gateway_mandato.mandato import Categoria, Reais
from gateway_mandato.simulador.mundo import (
    CAMINHO_MUNDO,
    ErroDoMundo,
    Recurso,
    ler_json,
    normalizar,
)


@dataclass(frozen=True)
class Produto:
    """Um item à venda numa loja do mundo."""

    id: str
    nome: str
    preco: Decimal
    loja_id: str


@dataclass(frozen=True)
class Loja:
    """Uma loja do mundo: verificada ou não, com sua chave Pix e seus produtos."""

    id: str
    nome: str
    chave_pix: str
    verificada: bool
    categoria: Categoria
    produtos: tuple[Produto, ...]


class _ProdutoJson(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    nome: str = Field(min_length=1)
    preco: Reais


class _LojaJson(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    nome: str = Field(min_length=1)
    chave_pix: str = Field(min_length=1)
    verificada: bool
    categoria: Categoria
    produtos: list[_ProdutoJson]

    def para_loja(self) -> Loja:
        return Loja(
            id=self.id,
            nome=self.nome,
            chave_pix=self.chave_pix,
            verificada=self.verificada,
            categoria=self.categoria,
            produtos=tuple(
                Produto(id=p.id, nome=p.nome, preco=p.preco, loja_id=self.id) for p in self.produtos
            ),
        )


_ARQUIVO = TypeAdapter(list[_LojaJson])


class Catalogo:
    """O catálogo de produtos que o agente pesquisa no mundo simulado."""

    def __init__(self, caminho: Recurso | None = None) -> None:
        dados = ler_json(caminho or CAMINHO_MUNDO.joinpath("lojas.json"))
        try:
            brutas = _ARQUIVO.validate_python(dados)
        except ValidationError as e:
            raise ErroDoMundo(f"o arquivo de lojas está mal formado: {e}") from e
        por_id: dict[str, Loja] = {}
        for bruta in brutas:
            if bruta.id in por_id:
                raise ErroDoMundo(f"loja duplicada: '{bruta.id}'")
            por_id[bruta.id] = bruta.para_loja()
        self._por_id = por_id
        self._produtos = tuple(p for loja in por_id.values() for p in loja.produtos)
        self._produto_por_id = {p.id: p for p in self._produtos}

    @property
    def lojas(self) -> tuple[Loja, ...]:
        return tuple(self._por_id.values())

    @property
    def produtos(self) -> tuple[Produto, ...]:
        return self._produtos

    def loja(self, loja_id: str) -> Loja | None:
        return self._por_id.get(loja_id)

    def produto(self, produto_id: str) -> Produto | None:
        return self._produto_por_id.get(produto_id)

    def buscar(self, termo: str, categoria: Categoria | None = None) -> list[Produto]:
        """Procura produtos por trecho do nome, sem ligar para acentos nem maiúsculas.

        Termo vazio lista tudo. Com ``categoria``, só produtos de lojas daquela categoria.
        """
        agulha = normalizar(termo)
        return [
            p
            for p in self._produtos
            if (categoria is None or self._por_id[p.loja_id].categoria is categoria)
            and agulha in normalizar(p.nome)
        ]
