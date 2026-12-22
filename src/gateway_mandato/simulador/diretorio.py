"""Diretório de chaves Pix simulado, no estilo do DICT do Banco Central.

Carrega as chaves de ``dados/chaves.json``, dentro do pacote, e resolve cada uma para os dados do
favorecido, como o diretório real faria. Implementa o contrato
``gateway_mandato.favorecidos.DiretorioDeChaves`` sem alterar o gateway: basta passar
uma instância onde o serviço espera um ``DiretorioDeChaves``.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from enum import StrEnum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    model_validator,
)

from gateway_mandato.mandato import Categoria
from gateway_mandato.simulador.mundo import (
    CAMINHO_MUNDO,
    ErroDoMundo,
    Recurso,
    ler_json,
)


class TipoChave(StrEnum):
    EMAIL = "email"
    CPF = "cpf"
    CNPJ = "cnpj"
    TELEFONE = "telefone"
    ALEATORIA = "aleatoria"


@dataclass(frozen=True)
class InfoFavorecido:
    """Os dados que o diretório devolve sobre o dono de uma chave Pix."""

    chave: str
    tipo_chave: TipoChave
    nome: str
    documento_mascarado: str
    psp: str
    loja_verificada: bool
    categoria: Categoria | None
    conta: str


_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_TELEFONE = re.compile(r"\+55\d{10,11}")


def _digito_cpf(base: str, primeiro_peso: int) -> int:
    soma = sum(int(d) * (primeiro_peso - i) for i, d in enumerate(base))
    return (soma * 10) % 11 % 10


def _cpf_valido(cpf: str) -> bool:
    return (
        len(cpf) == 11
        and len(set(cpf)) > 1
        and _digito_cpf(cpf[:9], 10) == int(cpf[9])
        and _digito_cpf(cpf[:10], 11) == int(cpf[10])
    )


def _digito_cnpj(base: str, pesos: tuple[int, ...]) -> int:
    resto = sum(int(d) * p for d, p in zip(base, pesos, strict=True)) % 11
    return 0 if resto < 2 else 11 - resto


def _cnpj_valido(cnpj: str) -> bool:
    return (
        len(cnpj) == 14
        and len(set(cnpj)) > 1
        and _digito_cnpj(cnpj[:12], (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)) == int(cnpj[12])
        and _digito_cnpj(cnpj[:13], (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)) == int(cnpj[13])
    )


def validar_chave(tipo: TipoChave, chave: str) -> None:
    """Confere o formato da chave conforme o tipo. Formato inválido vira ``ErroDoMundo``."""
    valido: bool
    match tipo:
        case TipoChave.EMAIL:
            valido = _EMAIL.fullmatch(chave) is not None
        case TipoChave.CPF:
            valido = chave.isdigit() and _cpf_valido(chave)
        case TipoChave.CNPJ:
            valido = chave.isdigit() and _cnpj_valido(chave)
        case TipoChave.TELEFONE:
            valido = _TELEFONE.fullmatch(chave) is not None
        case TipoChave.ALEATORIA:
            try:
                uuid.UUID(chave)
                valido = True
            except ValueError:
                valido = False
    if not valido:
        raise ErroDoMundo(f"a chave '{chave}' não é um '{tipo.value}' válido")


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chave: str = Field(min_length=1, max_length=77)
    tipo_chave: TipoChave
    nome: str = Field(min_length=1)
    documento_mascarado: str = Field(min_length=1)
    psp: str = Field(min_length=1)
    loja_verificada: bool
    categoria: Categoria | None = None
    conta: str = Field(min_length=1)

    @model_validator(mode="after")
    def _formato_da_chave(self) -> _Entrada:
        validar_chave(self.tipo_chave, self.chave)
        return self

    def para_info(self) -> InfoFavorecido:
        return InfoFavorecido(
            chave=self.chave,
            tipo_chave=self.tipo_chave,
            nome=self.nome,
            documento_mascarado=self.documento_mascarado,
            psp=self.psp,
            loja_verificada=self.loja_verificada,
            categoria=self.categoria,
            conta=self.conta,
        )


_ARQUIVO = TypeAdapter(list[_Entrada])


class DiretorioSimulado:
    """Diretório de chaves carregado do pacote. Satisfaz o contrato ``DiretorioDeChaves``."""

    def __init__(self, caminho: Recurso | None = None) -> None:
        dados = ler_json(caminho or CAMINHO_MUNDO.joinpath("chaves.json"))
        try:
            entradas = _ARQUIVO.validate_python(dados)
        except ValidationError as e:
            raise ErroDoMundo(f"o arquivo de chaves está mal formado: {e}") from e
        por_chave: dict[str, InfoFavorecido] = {}
        for entrada in entradas:
            if entrada.chave in por_chave:
                raise ErroDoMundo(f"chave duplicada: '{entrada.chave}'")
            por_chave[entrada.chave] = entrada.para_info()
        self._por_chave = por_chave

    def resolver(self, chave: str) -> InfoFavorecido | None:
        return self._por_chave.get(chave)

    @property
    def entradas(self) -> tuple[InfoFavorecido, ...]:
        """Todas as chaves do diretório, na ordem do arquivo."""
        return tuple(self._por_chave.values())
