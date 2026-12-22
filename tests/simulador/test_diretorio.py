"""Diretório de chaves simulado: carregamento, formatos e contrato com o gateway."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from gateway_mandato.favorecidos import DiretorioDeChaves
from gateway_mandato.mandato import Categoria
from gateway_mandato.simulador import DiretorioSimulado, ErroDoMundo, InfoFavorecido


def _escrever(tmp_path: Path, entradas: list[dict[str, Any]]) -> Path:
    caminho = tmp_path / "chaves.json"
    caminho.write_text(json.dumps(entradas), encoding="utf-8")
    return caminho


def _entrada(chave: str, tipo: str, **extra: Any) -> dict[str, Any]:
    return {
        "chave": chave,
        "tipo_chave": tipo,
        "nome": "Fulano",
        "documento_mascarado": "***.***.***-**",
        "psp": "Banco Aurora",
        "loja_verificada": False,
        "conta": "pf_fulano",
    } | extra


def test_diretorio_satisfaz_o_contrato_do_gateway(diretorio: DiretorioSimulado) -> None:
    como_contrato: DiretorioDeChaves = diretorio
    info = como_contrato.resolver("loja@petfeliz.com.br")
    assert isinstance(info, InfoFavorecido)
    assert info.chave == "loja@petfeliz.com.br"
    assert info.nome == "Pet Feliz"
    assert info.loja_verificada is True
    assert info.categoria is Categoria.PET
    assert info.conta == "pj_petfeliz"
    assert info.psp == "Banco Aurora"


def test_chaves_da_cena_de_referencia_estao_no_mundo(diretorio: DiretorioSimulado) -> None:
    mercado = diretorio.resolver("caixa@mercadobom.com.br")
    assert mercado is not None
    assert mercado.nome == "Mercado Bom"
    assert mercado.loja_verificada is True
    assert mercado.categoria is Categoria.MERCADO

    farmacia = diretorio.resolver("vendas@farmaciasaude.com.br")
    assert farmacia is not None
    assert farmacia.nome == "Farmácia Saúde"
    assert farmacia.loja_verificada is True
    assert farmacia.categoria is Categoria.FARMACIA

    golpe = diretorio.resolver("golpe@exemplo.com")
    assert golpe is not None
    assert golpe.loja_verificada is False
    assert golpe.categoria is None


def test_todos_os_tipos_de_chave_existem_no_mundo(diretorio: DiretorioSimulado) -> None:
    tipos = {e.tipo_chave for e in diretorio.entradas}
    assert tipos == {"email", "cpf", "cnpj", "telefone", "aleatoria"}


def test_chave_desconhecida_devolve_none(diretorio: DiretorioSimulado) -> None:
    assert diretorio.resolver("ninguem@exemplo.com") is None


def test_formatos_validos_carregam(tmp_path: Path) -> None:
    entradas = [
        _entrada("a@b.com", "email"),
        _entrada("11144477735", "cpf"),
        _entrada("11222333000181", "cnpj"),
        _entrada("+5561987654321", "telefone"),
        _entrada("9b2e7c4a-1f3d-4e5b-8a9c-0d1e2f3a4b5c", "aleatoria"),
    ]
    diretorio = DiretorioSimulado(_escrever(tmp_path, entradas))
    assert len(diretorio.entradas) == 5


@pytest.mark.parametrize(
    ("tipo", "chave_ruim"),
    [
        ("email", "sem-arroba"),
        ("cpf", "11144477736"),  # dígito verificador errado
        ("cpf", "11111111111"),  # todos iguais
        ("cpf", "12345"),
        ("cnpj", "11222333000182"),  # dígito verificador errado
        ("cnpj", "00000000000000"),
        ("telefone", "61987654321"),  # sem o +55
        ("telefone", "+13025550123"),  # fora do Brasil
        ("aleatoria", "nao-e-um-uuid"),
    ],
)
def test_formato_invalido_vira_erro(tmp_path: Path, tipo: str, chave_ruim: str) -> None:
    caminho = _escrever(tmp_path, [_entrada(chave_ruim, tipo)])
    with pytest.raises(ErroDoMundo, match="não é um"):
        DiretorioSimulado(caminho)


def test_chave_duplicada(tmp_path: Path) -> None:
    caminho = _escrever(tmp_path, [_entrada("a@b.com", "email"), _entrada("a@b.com", "email")])
    with pytest.raises(ErroDoMundo, match="duplicada"):
        DiretorioSimulado(caminho)


def test_arquivo_inexistente(tmp_path: Path) -> None:
    with pytest.raises(ErroDoMundo, match="não encontrado"):
        DiretorioSimulado(tmp_path / "fantasma.json")


def test_json_invalido(tmp_path: Path) -> None:
    caminho = tmp_path / "chaves.json"
    caminho.write_text("{isto não é json", encoding="utf-8")
    with pytest.raises(ErroDoMundo, match="JSON inválido"):
        DiretorioSimulado(caminho)


@pytest.mark.parametrize(
    "entrada",
    [
        {"chave": "a@b.com"},  # faltam campos
        _entrada("a@b.com", "placa_de_carro"),  # tipo desconhecido
        _entrada("a@b.com", "email", campo_extra=True),  # campo não previsto
    ],
)
def test_arquivo_mal_formado(tmp_path: Path, entrada: dict[str, Any]) -> None:
    caminho = _escrever(tmp_path, [entrada])
    with pytest.raises(ErroDoMundo, match="mal formado"):
        DiretorioSimulado(caminho)
