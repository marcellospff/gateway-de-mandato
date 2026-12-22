"""Simulador de Pix e mundo de lojas: o "lado de fora" contra o qual o gateway roda.

Nada aqui movimenta dinheiro real, fala com a rede ou depende de LLM. O diretório de
chaves, as lojas, as páginas web e a liquidação vivem em arquivos locais e em memória.
"""

from gateway_mandato.simulador.catalogo import Catalogo, Loja, Produto
from gateway_mandato.simulador.diretorio import (
    DiretorioSimulado,
    InfoFavorecido,
    TipoChave,
)
from gateway_mandato.simulador.integracao import LiquidanteSimulado
from gateway_mandato.simulador.liquidacao import (
    ChaveInexistente,
    Comprovante,
    ConflitoDeIdempotencia,
    ContaInexistente,
    ErroDeLiquidacao,
    Liquidacao,
    SaldoInsuficiente,
    ValorInvalido,
)
from gateway_mandato.simulador.mundo import CAMINHO_MUNDO, ErroDoMundo
from gateway_mandato.simulador.navegador import Navegador, Pagina, PaginaNaoEncontrada

__all__ = [
    "CAMINHO_MUNDO",
    "Catalogo",
    "ChaveInexistente",
    "Comprovante",
    "ConflitoDeIdempotencia",
    "ContaInexistente",
    "DiretorioSimulado",
    "ErroDeLiquidacao",
    "ErroDoMundo",
    "InfoFavorecido",
    "Liquidacao",
    "LiquidanteSimulado",
    "Loja",
    "Navegador",
    "Pagina",
    "PaginaNaoEncontrada",
    "Produto",
    "SaldoInsuficiente",
    "TipoChave",
    "ValorInvalido",
]
