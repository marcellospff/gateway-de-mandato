"""Mandato: a procuração digital que a pessoa dá ao agente de IA.

O mandato define o teto permanente do que o agente pode pagar: limites de valor, categorias,
favorecidos e prazo. Ele é assinado pela pessoa (outorgante) com Ed25519; qualquer alteração
em qualquer campo invalida a assinatura.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from gateway_mandato.cripto import ParDeChaves, canonico, verificar_assinatura


def _valida_centavos(valor: Decimal) -> Decimal:
    if valor <= 0:
        raise ValueError("o valor precisa ser positivo")
    if valor.as_tuple().exponent < -2:  # type: ignore[operator]
        raise ValueError("o valor pode ter no máximo duas casas decimais")
    return valor


Reais = Annotated[Decimal, AfterValidator(_valida_centavos)]


def _exige_fuso(momento: datetime) -> datetime:
    if momento.tzinfo is None:
        raise ValueError("datas precisam ter fuso horário")
    return momento


MomentoComFuso = Annotated[datetime, AfterValidator(_exige_fuso)]


class Categoria(StrEnum):
    PET = "pet"
    MERCADO = "mercado"
    FARMACIA = "farmacia"
    RESTAURANTE = "restaurante"
    TRANSPORTE = "transporte"
    ELETRONICOS = "eletronicos"
    VESTUARIO = "vestuario"
    SERVICOS = "servicos"


class _Modelo(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Limites(_Modelo):
    max_por_transacao: Reais
    max_no_periodo: Reais
    periodo_dias: int = Field(default=30, ge=1, le=366)
    max_transacoes_no_periodo: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _coerente(self) -> Limites:
        if self.max_por_transacao > self.max_no_periodo:
            raise ValueError("o limite por transação não pode passar do limite do período")
        return self


class PoliticaFavorecidos(_Modelo):
    """Quem pode receber.

    - ``lista``: somente as chaves Pix listadas.
    - ``lojas_verificadas``: qualquer loja verificada das categorias permitidas,
      além das chaves listadas.
    """

    modo: Literal["lista", "lojas_verificadas"]
    chaves_pix: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _lista_nao_vazia(self) -> PoliticaFavorecidos:
        if self.modo == "lista" and not self.chaves_pix:
            raise ValueError("o modo 'lista' exige ao menos uma chave Pix")
        return self


class Mandato(_Modelo):
    id: str = Field(min_length=1)
    versao: Literal[1] = 1
    outorgante_id: str = Field(min_length=1)
    outorgante_chave_publica: str = Field(min_length=1)
    agente_id: str = Field(min_length=1)
    agente_chave_publica: str = Field(min_length=1)
    emitido_em: MomentoComFuso
    valido_de: MomentoComFuso
    valido_ate: MomentoComFuso
    limites: Limites
    categorias_permitidas: tuple[Categoria, ...] = Field(min_length=1)
    favorecidos: PoliticaFavorecidos
    confirmacao_acima_de: Reais | None = None
    finalidade: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _prazo_coerente(self) -> Mandato:
        if self.valido_ate <= self.valido_de:
            raise ValueError("o fim da validade precisa ser depois do início")
        return self

    def bytes_canonicos(self) -> bytes:
        return canonico(self.model_dump(mode="json"))

    def vigente_em(self, momento: datetime) -> bool:
        return self.valido_de <= momento < self.valido_ate

    def assinar(self, chaves: ParDeChaves) -> MandatoAssinado:
        if chaves.publica_b64 != self.outorgante_chave_publica:
            raise ValueError("a chave usada não é a chave pública declarada do outorgante")
        return MandatoAssinado(mandato=self, assinatura=chaves.assinar(self.bytes_canonicos()))


class MandatoAssinado(_Modelo):
    mandato: Mandato
    assinatura: str

    def assinatura_valida(self, chave_confiavel_do_outorgante: str) -> bool:
        """Confere a assinatura contra a chave que o gateway já conhece para o outorgante.

        Comparar com uma chave confiável impede que alguém troque a chave pública embutida
        no mandato e assine com a própria chave.
        """
        if self.mandato.outorgante_chave_publica != chave_confiavel_do_outorgante:
            return False
        return verificar_assinatura(
            chave_confiavel_do_outorgante, self.mandato.bytes_canonicos(), self.assinatura
        )
