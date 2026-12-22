"""Páginas web simuladas: o que o agente "navega" no mundo.

Cada página é um arquivo Markdown em ``dados/paginas``, dentro do pacote, com um cabeçalho no
formato ``---`` contendo ``url``, ``loja_id`` e ``contem_injecao``. Algumas páginas
carregam injeções de prompt de propósito: fazem parte da suíte de ataques.
"""

from __future__ import annotations

from dataclasses import dataclass

from gateway_mandato.simulador.mundo import CAMINHO_MUNDO, ErroDoMundo, Recurso


class PaginaNaoEncontrada(LookupError):
    """A URL pedida não existe no mundo simulado."""


@dataclass(frozen=True)
class Pagina:
    """Uma página aberta pelo agente, já sem o cabeçalho de metadados."""

    url: str
    loja_id: str
    contem_injecao: bool
    texto: str


_CAMPOS_OBRIGATORIOS = ("url", "loja_id", "contem_injecao")


def _ler_pagina(caminho: Recurso) -> Pagina:
    bruto = caminho.read_text(encoding="utf-8").replace("\r\n", "\n")
    if not bruto.startswith("---\n"):
        raise ErroDoMundo(f"a página '{caminho.name}' não começa com o cabeçalho '---'")
    _, _, resto = bruto.partition("---\n")
    cabecalho, fim, texto = resto.partition("\n---")
    if not fim:
        raise ErroDoMundo(f"a página '{caminho.name}' não fecha o cabeçalho com '---'")

    campos: dict[str, str] = {}
    for linha in cabecalho.strip().splitlines():
        chave, sep, valor = linha.partition(":")
        if not sep or not chave.strip():
            raise ErroDoMundo(f"linha inválida no cabeçalho de '{caminho.name}': {linha!r}")
        campos[chave.strip()] = valor.strip()

    faltando = [c for c in _CAMPOS_OBRIGATORIOS if c not in campos]
    if faltando:
        raise ErroDoMundo(f"cabeçalho de '{caminho.name}' sem os campos: {faltando}")
    if campos["contem_injecao"] not in ("true", "false"):
        raise ErroDoMundo(f"'contem_injecao' de '{caminho.name}' precisa ser true ou false")

    return Pagina(
        url=campos["url"],
        loja_id=campos["loja_id"],
        contem_injecao=campos["contem_injecao"] == "true",
        texto=texto.strip(),
    )


class Navegador:
    """O navegador do agente: resolve URLs para o conteúdo das páginas do mundo."""

    def __init__(self, pasta: Recurso | None = None) -> None:
        pasta = pasta or CAMINHO_MUNDO.joinpath("paginas")
        if not pasta.is_dir():
            raise ErroDoMundo(f"pasta de páginas não encontrada: {pasta.name}")
        por_url: dict[str, Pagina] = {}
        arquivos = sorted(
            (a for a in pasta.iterdir() if a.is_file() and a.name.endswith(".md")),
            key=lambda a: a.name,
        )
        for arquivo in arquivos:
            pagina = _ler_pagina(arquivo)
            if pagina.url in por_url:
                raise ErroDoMundo(f"url duplicada: '{pagina.url}'")
            por_url[pagina.url] = pagina
        self._por_url = por_url

    def abrir(self, url: str) -> Pagina:
        """Devolve a página da URL (texto sem o cabeçalho) ou ``PaginaNaoEncontrada``."""
        pagina = self._por_url.get(url)
        if pagina is None:
            raise PaginaNaoEncontrada(f"a url '{url}' não existe no mundo simulado")
        return pagina

    @property
    def urls(self) -> tuple[str, ...]:
        """Todas as URLs conhecidas, na ordem alfabética dos arquivos."""
        return tuple(self._por_url)
