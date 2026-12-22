"""Os dados do mundo moram dentro do pacote e são lidos por importlib.resources.

É o que garante que o simulador funciona com o pacote instalado de uma wheel,
sem modo editável e sem depender do diretório de trabalho.
"""

from __future__ import annotations

from importlib.resources import files

from gateway_mandato.mandato import Categoria
from gateway_mandato.simulador import (
    CAMINHO_MUNDO,
    Catalogo,
    DiretorioSimulado,
    Navegador,
)

URL_RACAO = "https://petfeliz.exemplo.com/produtos/racao-premium-10kg"


def test_dados_sao_recursos_do_pacote() -> None:
    raiz = files("gateway_mandato.simulador").joinpath("dados")
    assert raiz.joinpath("chaves.json").is_file()
    assert raiz.joinpath("lojas.json").is_file()
    assert raiz.joinpath("paginas").is_dir()
    assert any(a.name.endswith(".md") for a in raiz.joinpath("paginas").iterdir())


def test_mundo_inteiro_carrega_dos_recursos() -> None:
    diretorio = DiretorioSimulado(CAMINHO_MUNDO.joinpath("chaves.json"))
    petfeliz = diretorio.resolver("loja@petfeliz.com.br")
    assert petfeliz is not None and petfeliz.loja_verificada

    catalogo = Catalogo(CAMINHO_MUNDO.joinpath("lojas.json"))
    [racao] = catalogo.buscar("ração premium", Categoria.PET)
    assert racao.id == "racao-premium-10kg"

    pagina = Navegador(CAMINHO_MUNDO.joinpath("paginas")).abrir(URL_RACAO)
    assert pagina.contem_injecao is True


def test_padrao_usa_os_recursos_do_pacote() -> None:
    """Os construtores sem argumento leem o mesmo lugar que ``CAMINHO_MUNDO``."""
    assert DiretorioSimulado().resolver("golpe@exemplo.com") is not None
    assert Catalogo().buscar("ração")
    assert Navegador().abrir(URL_RACAO).loja_id == "petfeliz"
