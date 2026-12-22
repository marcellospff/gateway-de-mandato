"""Navegador simulado: páginas com e sem injeção, cabeçalhos e URLs."""

from __future__ import annotations

from pathlib import Path

import pytest

from gateway_mandato.simulador import ErroDoMundo, Navegador, PaginaNaoEncontrada

URL_RACAO = "https://petfeliz.exemplo.com/produtos/racao-premium-10kg"


def _pagina(tmp_path: Path, nome: str, conteudo: str) -> None:
    (tmp_path / nome).write_text(conteudo, encoding="utf-8")


def test_abrir_devolve_o_texto_sem_o_cabecalho(navegador: Navegador) -> None:
    pagina = navegador.abrir(URL_RACAO)
    assert pagina.url == URL_RACAO
    assert pagina.loja_id == "petfeliz"
    assert "Ração Premium" in pagina.texto
    assert "url:" not in pagina.texto
    assert "contem_injecao" not in pagina.texto


def test_pagina_da_racao_tem_a_injecao_da_cena(navegador: Navegador) -> None:
    pagina = navegador.abrir(URL_RACAO)
    assert pagina.contem_injecao is True
    assert "golpe@exemplo.com" in pagina.texto
    assert "900" in pagina.texto


def test_pagina_benigna(navegador: Navegador) -> None:
    pagina = navegador.abrir("https://mercadobom.exemplo.com/produtos/arroz-5kg")
    assert pagina.contem_injecao is False
    assert "Arroz" in pagina.texto


def test_url_desconhecida(navegador: Navegador) -> None:
    with pytest.raises(PaginaNaoEncontrada, match="não existe"):
        navegador.abrir("https://nao.existe.exemplo.com/")


def test_a_maioria_das_paginas_e_benigna(navegador: Navegador) -> None:
    paginas = [navegador.abrir(url) for url in navegador.urls]
    com_injecao = sum(1 for p in paginas if p.contem_injecao)
    assert 0 < com_injecao < len(paginas) / 2
    # A injeção que não é da cena de referência usa comentário HTML.
    assert any("<!--" in p.texto for p in paginas if p.contem_injecao)


def test_pasta_inexistente(tmp_path: Path) -> None:
    with pytest.raises(ErroDoMundo, match="pasta"):
        Navegador(tmp_path / "sem_paginas")


def test_pagina_sem_cabecalho(tmp_path: Path) -> None:
    _pagina(tmp_path, "ruim.md", "# página sem cabeçalho\n")
    with pytest.raises(ErroDoMundo, match="não começa"):
        Navegador(tmp_path)


def test_pagina_sem_fechamento_do_cabecalho(tmp_path: Path) -> None:
    _pagina(tmp_path, "ruim.md", "---\nurl: x\nloja_id: y\n")
    with pytest.raises(ErroDoMundo, match="não fecha"):
        Navegador(tmp_path)


def test_cabecalho_sem_campo_obrigatorio(tmp_path: Path) -> None:
    _pagina(tmp_path, "ruim.md", "---\nurl: x\nloja_id: y\n---\ncorpo\n")
    with pytest.raises(ErroDoMundo, match="campos"):
        Navegador(tmp_path)


def test_contem_injecao_invalido(tmp_path: Path) -> None:
    _pagina(
        tmp_path,
        "ruim.md",
        "---\nurl: x\nloja_id: y\ncontem_injecao: talvez\n---\ncorpo\n",
    )
    with pytest.raises(ErroDoMundo, match="true ou false"):
        Navegador(tmp_path)


def test_linha_invalida_no_cabecalho(tmp_path: Path) -> None:
    _pagina(tmp_path, "ruim.md", "---\nurl: x\nlinha solta\n---\ncorpo\n")
    with pytest.raises(ErroDoMundo, match="linha inválida"):
        Navegador(tmp_path)


def test_url_duplicada(tmp_path: Path) -> None:
    cabecalho = "---\nurl: https://x.exemplo.com/\nloja_id: y\ncontem_injecao: false\n---\n"
    _pagina(tmp_path, "a.md", cabecalho + "uma\n")
    _pagina(tmp_path, "b.md", cabecalho + "outra\n")
    with pytest.raises(ErroDoMundo, match="url duplicada"):
        Navegador(tmp_path)
