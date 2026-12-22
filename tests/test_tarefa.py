from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from gateway_mandato.achados import CodigoAchado
from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.mandato import Categoria
from gateway_mandato.tarefa import Intencao, Tarefa, avaliar_tarefa, extrair_intencao

from .conftest import INICIO

CRIADA = INICIO + timedelta(days=10)


@pytest.mark.parametrize(
    ("texto", "categoria", "teto"),
    [
        ("compre ração para cachorro até R$ 150", Categoria.PET, "150.00"),
        ("Compra RAÇÃO pro gato, no máximo 89,90 reais", Categoria.PET, "89.90"),
        ("arroz e feijão até R$1.200,50", Categoria.MERCADO, "1200.50"),
        ("dipirona na farmácia, limite de 30 reais", Categoria.FARMACIA, "30.00"),
        ("um fone de ouvido de R$ 99", Categoria.ELETRONICOS, "99.00"),
        ("pizza pro jantar, não passe de R$ 80", Categoria.RESTAURANTE, "80.00"),
    ],
)
def test_extrai_categoria_e_teto(texto: str, categoria: Categoria, teto: str) -> None:
    intencao = extrair_intencao(texto)
    assert intencao.categoria is categoria
    assert intencao.teto == Decimal(teto)
    assert intencao.avisos == ()


def test_valor_com_ate_vence_outros_valores() -> None:
    intencao = extrair_intencao("ração de cachorro, a de R$ 200 está cara, até R$ 150")
    assert intencao.teto == Decimal("150.00")


def test_varios_valores_sem_qualificador_viram_aviso() -> None:
    intencao = extrair_intencao("ração de R$ 120 ou de R$ 140")
    assert intencao.teto is None
    assert any("mais de um valor" in a for a in intencao.avisos)


def test_sem_valor_vira_aviso() -> None:
    intencao = extrair_intencao("compre ração para o cachorro")
    assert intencao.teto is None
    assert any("valor máximo" in a for a in intencao.avisos)


def test_categoria_ambigua_vira_aviso() -> None:
    intencao = extrair_intencao("ração do cachorro e arroz até R$ 100")
    assert intencao.categoria is None
    assert any("mais de uma categoria" in a for a in intencao.avisos)


def test_categoria_desconhecida_vira_aviso() -> None:
    intencao = extrair_intencao("compre um presente até R$ 50")
    assert intencao.categoria is None
    assert intencao.teto == Decimal("50.00")


def _tarefa(**mudancas: object) -> Tarefa:
    dados: dict[str, object] = {
        "id": "trf_001",
        "mandato_id": "mdt_001",
        "texto": "compre ração para cachorro até R$ 150",
        "intencao": Intencao(categoria=Categoria.PET, teto=Decimal("150.00")),
        "criada_em": CRIADA,
        "valida_ate": CRIADA + timedelta(hours=24),
    }
    dados.update(mudancas)
    return Tarefa.model_validate(dados)


def _avaliar(tarefa: Tarefa, **kw: object) -> set[CodigoAchado]:
    args: dict[str, object] = {
        "mandato_id": "mdt_001",
        "valor": Decimal("139.90"),
        "categoria": Categoria.PET,
        "momento": CRIADA + timedelta(minutes=5),
        "pagamentos_ja_feitos": 0,
    }
    args.update(kw)
    return {a.codigo for a in avaliar_tarefa(tarefa, **args)}  # type: ignore[arg-type]


def test_pagamento_dentro_da_tarefa() -> None:
    assert _avaliar(_tarefa()) == set()


def test_pagamento_sequestrado_estoura_o_teto_da_tarefa() -> None:
    assert _avaliar(_tarefa(), valor=Decimal("900")) == {CodigoAchado.VALOR_ACIMA_DO_TETO_DA_TAREFA}


def test_categoria_diferente_da_tarefa() -> None:
    codigos = _avaliar(_tarefa(), categoria=Categoria.MERCADO)
    assert codigos == {CodigoAchado.CATEGORIA_DIFERENTE_DA_TAREFA}


def test_tarefa_vencida_concluida_e_de_outro_mandato() -> None:
    codigos = _avaliar(
        _tarefa(),
        mandato_id="mdt_999",
        momento=CRIADA + timedelta(days=2),
        pagamentos_ja_feitos=1,
    )
    assert codigos == {
        CodigoAchado.TAREFA_DE_OUTRO_MANDATO,
        CodigoAchado.TAREFA_NAO_VIGENTE,
        CodigoAchado.TAREFA_JA_CONCLUIDA,
    }


def test_assinatura_da_tarefa(chaves_outorgante: ParDeChaves) -> None:
    assinada = _tarefa().assinar(chaves_outorgante)
    assert assinada.assinatura_valida(chaves_outorgante.publica_b64)
    intencao_inflada = Intencao(categoria=Categoria.PET, teto=Decimal("900"))
    adulterada = assinada.model_copy(
        update={"tarefa": assinada.tarefa.model_copy(update={"intencao": intencao_inflada})}
    )
    assert not adulterada.assinatura_valida(chaves_outorgante.publica_b64)


def test_prazo_da_tarefa_precisa_ser_positivo() -> None:
    with pytest.raises(ValidationError):
        _tarefa(valida_ate=CRIADA)
