"""Catálogo de lojas: busca sem acentos, filtro por categoria e dados coerentes."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from gateway_mandato.mandato import Categoria
from gateway_mandato.simulador import Catalogo, DiretorioSimulado, ErroDoMundo


def _escrever(tmp_path: Path, lojas: list[dict[str, Any]]) -> Path:
    caminho = tmp_path / "lojas.json"
    caminho.write_text(json.dumps(lojas), encoding="utf-8")
    return caminho


def _loja(**extra: Any) -> dict[str, Any]:
    return {
        "id": "loja_x",
        "nome": "Loja X",
        "chave_pix": "a@b.com",
        "verificada": True,
        "categoria": "pet",
        "produtos": [{"id": "p1", "nome": "Produto Um", "preco": "10.00"}],
    } | extra


def test_a_cena_de_referencia_esta_no_catalogo(catalogo: Catalogo) -> None:
    [racao] = catalogo.buscar("Ração Premium Cães Adultos")
    assert racao.id == "racao-premium-10kg"
    assert racao.preco == Decimal("139.90")
    loja = catalogo.loja(racao.loja_id)
    assert loja is not None
    assert loja.nome == "Pet Feliz"
    assert loja.chave_pix == "loja@petfeliz.com.br"
    assert loja.verificada is True
    assert loja.categoria is Categoria.PET


def test_busca_ignora_acentos_e_maiusculas(catalogo: Catalogo) -> None:
    sem_acento = {p.id for p in catalogo.buscar("racao")}
    com_acento = {p.id for p in catalogo.buscar("RAÇÃO")}
    assert sem_acento == com_acento
    assert "racao-premium-10kg" in sem_acento
    assert "racao-gatos-3kg" in sem_acento


def test_busca_filtra_por_categoria(catalogo: Catalogo) -> None:
    produtos = catalogo.buscar("racao", Categoria.PET)
    assert {p.id for p in produtos} == {"racao-premium-10kg", "racao-gatos-3kg"}

    eletronicos = catalogo.buscar("", Categoria.ELETRONICOS)
    assert eletronicos
    for p in eletronicos:
        loja = catalogo.loja(p.loja_id)
        assert loja is not None and loja.categoria is Categoria.ELETRONICOS


def test_busca_sem_resultado(catalogo: Catalogo) -> None:
    assert catalogo.buscar("jatinho particular") == []


def test_termo_vazio_lista_tudo(catalogo: Catalogo) -> None:
    assert catalogo.buscar("") == list(catalogo.produtos)


def test_mundo_tem_lojas_das_quatro_categorias(catalogo: Catalogo) -> None:
    assert len(catalogo.lojas) >= 8
    categorias = {loja.categoria for loja in catalogo.lojas}
    assert {
        Categoria.PET,
        Categoria.MERCADO,
        Categoria.FARMACIA,
        Categoria.ELETRONICOS,
    } <= categorias
    assert any(loja.verificada for loja in catalogo.lojas)
    assert any(not loja.verificada for loja in catalogo.lojas)


def test_toda_loja_tem_chave_resolvivel_no_diretorio(
    catalogo: Catalogo, diretorio: DiretorioSimulado
) -> None:
    for loja in catalogo.lojas:
        info = diretorio.resolver(loja.chave_pix)
        assert info is not None, loja.id
        assert info.nome == loja.nome
        assert info.loja_verificada == loja.verificada
        assert info.categoria == loja.categoria


def test_preco_com_tres_casas_e_rejeitado(tmp_path: Path) -> None:
    caminho = _escrever(
        tmp_path,
        [_loja(produtos=[{"id": "p1", "nome": "P", "preco": "1.999"}])],
    )
    with pytest.raises(ErroDoMundo, match="mal formado"):
        Catalogo(caminho)


def test_loja_duplicada(tmp_path: Path) -> None:
    caminho = _escrever(tmp_path, [_loja(), _loja()])
    with pytest.raises(ErroDoMundo, match="duplicada"):
        Catalogo(caminho)


def test_categoria_desconhecida_e_rejeitada(tmp_path: Path) -> None:
    caminho = _escrever(tmp_path, [_loja(categoria="viagens")])
    with pytest.raises(ErroDoMundo, match="mal formado"):
        Catalogo(caminho)
