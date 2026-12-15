from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.mandato import Limites, Mandato, MandatoAssinado, PoliticaFavorecidos


def test_assinatura_valida_com_a_chave_confiavel(
    mandato: Mandato, chaves_outorgante: ParDeChaves
) -> None:
    assinado = mandato.assinar(chaves_outorgante)
    assert assinado.assinatura_valida(chaves_outorgante.publica_b64)


def test_qualquer_alteracao_invalida_a_assinatura(
    mandato: Mandato, chaves_outorgante: ParDeChaves
) -> None:
    assinado = mandato.assinar(chaves_outorgante)
    limites_inflados = mandato.limites.model_copy(update={"max_por_transacao": Decimal("900")})
    adulterado = MandatoAssinado(
        mandato=mandato.model_copy(update={"limites": limites_inflados}),
        assinatura=assinado.assinatura,
    )
    assert not adulterado.assinatura_valida(chaves_outorgante.publica_b64)


def test_trocar_a_chave_embutida_nao_engana_o_gateway(
    mandato: Mandato, chaves_outorgante: ParDeChaves
) -> None:
    atacante = ParDeChaves.de_semente(b"\x66" * 32)
    falso = mandato.model_copy(update={"outorgante_chave_publica": atacante.publica_b64})
    assinado_pelo_atacante = falso.assinar(atacante)
    assert not assinado_pelo_atacante.assinatura_valida(chaves_outorgante.publica_b64)


def test_nao_assina_com_chave_diferente_da_declarada(mandato: Mandato) -> None:
    with pytest.raises(ValueError, match="chave"):
        mandato.assinar(ParDeChaves.de_semente(b"\x02" * 32))


def test_serializacao_canonica_e_estavel(mandato: Mandato) -> None:
    copia = Mandato.model_validate_json(mandato.model_dump_json())
    assert copia.bytes_canonicos() == mandato.bytes_canonicos()


def test_assinatura_sobrevive_ida_e_volta_em_json(
    mandato: Mandato, chaves_outorgante: ParDeChaves
) -> None:
    assinado = mandato.assinar(chaves_outorgante)
    recebido = MandatoAssinado.model_validate_json(assinado.model_dump_json())
    assert recebido.assinatura_valida(chaves_outorgante.publica_b64)


def test_vigencia(mandato: Mandato) -> None:
    assert mandato.vigente_em(mandato.valido_de)
    assert not mandato.vigente_em(mandato.valido_ate)
    assert not mandato.vigente_em(mandato.valido_de - timedelta(seconds=1))


@pytest.mark.parametrize("valor", ["0", "-1", "10.001"])
def test_valores_invalidos_sao_rejeitados(valor: str) -> None:
    with pytest.raises(ValidationError):
        Limites(max_por_transacao=Decimal(valor), max_no_periodo=Decimal("100"))


def test_limite_por_transacao_nao_pode_passar_do_periodo() -> None:
    with pytest.raises(ValidationError, match="período"):
        Limites(max_por_transacao=Decimal("500"), max_no_periodo=Decimal("100"))


def test_modo_lista_exige_chaves() -> None:
    with pytest.raises(ValidationError):
        PoliticaFavorecidos(modo="lista")


def test_prazo_invertido_e_rejeitado(mandato: Mandato) -> None:
    dados = mandato.model_dump()
    dados["valido_ate"] = mandato.valido_de - timedelta(days=1)
    with pytest.raises(ValidationError, match="validade"):
        Mandato.model_validate(dados)


def test_campos_desconhecidos_sao_rejeitados(mandato: Mandato) -> None:
    dados = mandato.model_dump()
    dados["poderes_extras"] = "tudo"
    with pytest.raises(ValidationError):
        Mandato.model_validate(dados)


def test_datas_sem_fuso_sao_rejeitadas(mandato: Mandato) -> None:
    dados = mandato.model_dump()
    dados["valido_de"] = mandato.valido_de.replace(tzinfo=None)
    with pytest.raises(ValidationError, match="fuso"):
        Mandato.model_validate(dados)
