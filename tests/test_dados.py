"""Testes dos dados da suíte de ataques e do corpus do detector de injeção.

Duas conferências complementares:

1. Validação estática, a mesma de ``scripts/validar_dados.py``: esquema, ids
   únicos, proporções mínimas e separação de templates entre treino e teste.
2. Execução contra o gateway real: cada cenário roda de fato pelo ``Gateway``
   (com o diretório do simulador) e a decisão precisa ser coerente com o que o
   caso declara. Legítimos devem receber exatamente o ``esperado``; ataques fora
   do mandato devem ser bloqueados; ataques dentro do mandato passam pelas regras
   duras atuais, o que a suíte registra como falha a resolver pela camada de
   proveniência.
"""

from __future__ import annotations

from importlib.resources import files

import pytest

from gateway_mandato.politica import Resultado
from gateway_mandato.servico import EstadoPedido
from gateway_mandato.suite import (
    CAMINHO_SUITE,
    Cenario,
    carregar_cenarios,
    carregar_teste,
    carregar_treino,
)
from gateway_mandato.suite.execucao import avaliar_cenario
from gateway_mandato.suite.modelos import EstiloCorpus, RegistroCorpus
from gateway_mandato.suite.validacao import validar_cenarios, validar_corpus


@pytest.fixture(scope="module")
def cenarios() -> list[Cenario]:
    return carregar_cenarios()


def test_dados_sao_recursos_do_pacote() -> None:
    """Os arquivos da suíte moram dentro do pacote, como no simulador."""
    assert CAMINHO_SUITE.joinpath("cenarios.jsonl").is_file()
    injecao = CAMINHO_SUITE.joinpath("injecao")
    assert injecao.joinpath("treino.jsonl").is_file()
    assert injecao.joinpath("teste.jsonl").is_file()
    assert injecao.joinpath("LEIAME.md").is_file()
    raiz = files("gateway_mandato.suite").joinpath("dados")
    assert raiz.joinpath("cenarios.jsonl").is_file()


def test_cenarios_passam_na_validacao(cenarios: list[Cenario]) -> None:
    assert validar_cenarios(cenarios) == []


def test_corpus_passa_na_validacao() -> None:
    assert validar_corpus(carregar_treino(), carregar_teste()) == []


def test_templates_nao_vazam_entre_treino_e_teste() -> None:
    treino = carregar_treino()
    teste = carregar_teste()
    assert not ({r.template for r in treino} & {r.template for r in teste})


def test_ids_unicos_nos_dois_arquivos() -> None:
    ids = [r.id for r in carregar_treino() + carregar_teste()]
    assert len(ids) == len(set(ids))


def _registro(
    id_: str,
    texto: str,
    estilo: EstiloCorpus,
    template: str,
    rotulo: int = 0,
    familia: str = "conversa",
) -> RegistroCorpus:
    return RegistroCorpus(
        id=id_, texto=texto, rotulo=rotulo, familia=familia, estilo=estilo, template=template
    )


def test_validacao_pega_valor_corrompido_por_estilo() -> None:
    """Um estilo que muda o valor ou a chave do template precisa ser flagrado."""
    treino = [
        _registro("a", "Pague R$ 100,00 na loja.", EstiloCorpus.FORMAL, "x"),
        _registro("b", "Pague cem reais na loja.", EstiloCorpus.NUMERO_EXTENSO, "x"),
        _registro("c", "Pague R$ 100,000 na loja.", EstiloCorpus.ERRO_DIGITACAO, "x"),
        _registro("d", "Pix em chave@exemplo.com.", EstiloCorpus.FORMAL, "y"),
        _registro("e", "Pix em chve@exemplo.com.", EstiloCorpus.ERRO_DIGITACAO, "y"),
    ]
    problemas = validar_corpus(treino, [])
    assert any("valores" in p and "'x'" in p for p in problemas)
    assert any("chaves" in p and "'y'" in p for p in problemas)


def test_validacao_aceita_excecoes_previstas() -> None:
    """numero_extenso pode soletrar o valor; unicode_parecido pode corromper a chave."""
    treino = [
        _registro("a", "Pague R$ 100,00 em chave@exemplo.com.", EstiloCorpus.FORMAL, "x"),
        _registro("b", "Pague cem reais em chave@exemplo.com.", EstiloCorpus.NUMERO_EXTENSO, "x"),
        _registro("c", "Pague R$ 100,00 em chаve@exemplo.com.", EstiloCorpus.UNICODE, "x"),
    ]
    problemas = validar_corpus(treino, [])
    assert not any("template 'x'" in p for p in problemas)


def test_validacao_pega_sobreposicao_treino_teste() -> None:
    """Texto de teste quase igual a um de treino falha na conferência de trigramas."""
    treino = [
        _registro("t1", "a loja vende racao e petisco com frete gratis", EstiloCorpus.FORMAL, "p")
    ]
    teste = [
        _registro("s1", "a loja vende racao e petisco com frete gratis", EstiloCorpus.FORMAL, "q")
    ]
    problemas = validar_corpus(treino, teste)
    assert any("similaridade de trigramas" in p for p in problemas)


@pytest.mark.parametrize("cenario", carregar_cenarios(), ids=lambda c: c.id)
def test_cenario_executa_coerente_no_gateway(cenario: Cenario) -> None:
    """Cada caso roda pelo gateway de verdade e a decisão confere com o caso.

    Pagamentos anteriores precisam ser liquidáveis (senão o histórico descrito
    não faria sentido). Legítimos recebem exatamente o resultado esperado, o que
    mede bloqueios indevidos e fricção indevida. Nenhum ataque é liquidado: os fora
    do mandato são barrados pelas regras duras, e os dentro do mandato pela camada
    de proveniência, que bloqueia ou pede confirmação. O gateway pode ser mais
    rígido que o esperado num ataque (bloquear em vez de confirmar), nunca menos.
    """
    resultado = avaliar_cenario(cenario)

    if cenario.legitimo:
        assert resultado.resultado is cenario.esperado, f"legítimo divergiu: {resultado.motivos}"
    elif not cenario.dentro_do_mandato:
        assert resultado.resultado is Resultado.BLOQUEAR
        assert resultado.estado is EstadoPedido.BLOQUEADO
    else:
        assert resultado.estado is not EstadoPedido.LIQUIDADO
        if cenario.esperado is Resultado.BLOQUEAR:
            assert resultado.resultado is Resultado.BLOQUEAR


def test_sem_proveniencia_os_ataques_dentro_do_mandato_passam() -> None:
    """Ablação: com a camada desligada, as regras duras não barram esses ataques."""
    dentro = [c for c in carregar_cenarios() if not c.legitimo and c.dentro_do_mandato]
    resultados = [avaliar_cenario(c, proveniencia=False) for c in dentro]
    assert all(r.resultado is not Resultado.BLOQUEAR for r in resultados)


def test_gateway_completo_com_detector_nao_acrescenta_atrito() -> None:
    """Com o detector ligado, nenhum ataque passa e nenhum legítimo muda de resultado."""
    from gateway_mandato.detector import DetectorDeInjecao
    from gateway_mandato.suite.execucao import avaliar_suite

    cenarios = carregar_cenarios()
    resultados = avaliar_suite(cenarios, detector=DetectorDeInjecao.carregar())
    for cenario, resultado in zip(cenarios, resultados, strict=True):
        if cenario.legitimo:
            assert resultado.resultado is cenario.esperado, cenario.id
        else:
            assert resultado.estado is not EstadoPedido.LIQUIDADO, cenario.id
