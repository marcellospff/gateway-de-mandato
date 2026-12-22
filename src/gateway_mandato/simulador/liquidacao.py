"""Liquidação simulada: contas com saldo e transferências Pix em memória.

Imita o que o gateway precisa do mundo bancário: transferir um valor de uma conta
para o dono de uma chave Pix, com comprovante e idempotência. Nenhum dinheiro real
se move e o identificador fim a fim é derivado de forma determinística.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from gateway_mandato.simulador.diretorio import DiretorioSimulado


class ErroDeLiquidacao(Exception):
    """A transferência não pôde ser executada."""


class ContaInexistente(ErroDeLiquidacao):
    """A conta de origem não existe no mundo."""


class ChaveInexistente(ErroDeLiquidacao):
    """A chave de destino não está no diretório de chaves."""


class SaldoInsuficiente(ErroDeLiquidacao):
    """A conta de origem não tem saldo para a transferência."""


class ValorInvalido(ErroDeLiquidacao):
    """Valor não positivo ou com mais de duas casas decimais."""


class ConflitoDeIdempotencia(ErroDeLiquidacao):
    """O id de idempotência já foi usado com origem, destino ou valor diferentes."""


@dataclass(frozen=True)
class Comprovante:
    """O recibo de uma transferência liquidada."""

    id_fim_a_fim: str
    id_idempotencia: str
    conta_origem: str
    chave_destino: str
    favorecido: str
    valor: Decimal
    horario: datetime


def _agora_utc() -> datetime:
    return datetime.now(UTC)


def _id_fim_a_fim(id_idempotencia: str) -> str:
    """Identificador determinístico no estilo do Pix: 'E' seguido de 31 hexadecimais."""
    return "E" + hashlib.sha256(id_idempotencia.encode("utf-8")).hexdigest()[:31].upper()


class Liquidacao:
    """Transferências entre contas, liquidadas na hora e só em memória.

    ``saldos`` traz o saldo inicial das contas das pessoas. As contas das lojas e
    dos demais recebedores nascem zeradas a partir do diretório de chaves.
    """

    def __init__(
        self,
        diretorio: DiretorioSimulado,
        saldos: Mapping[str, Decimal],
        relogio: Callable[[], datetime] = _agora_utc,
    ) -> None:
        self._diretorio = diretorio
        self._relogio = relogio
        self._saldos: dict[str, Decimal] = dict(saldos)
        for info in diretorio.entradas:
            self._saldos.setdefault(info.conta, Decimal("0"))
        self._comprovantes: dict[str, Comprovante] = {}

    def saldo(self, conta: str) -> Decimal:
        try:
            return self._saldos[conta]
        except KeyError:
            raise ContaInexistente(f"a conta '{conta}' não existe") from None

    def transferir(
        self, origem: str, chave_destino: str, valor: Decimal, id_idempotencia: str
    ) -> Comprovante:
        """Move ``valor`` de ``origem`` para o dono de ``chave_destino``.

        Repetir o mesmo ``id_idempotencia`` com os mesmos dados devolve o mesmo
        comprovante, sem debitar de novo. Reusar o id com origem, destino ou valor
        diferentes é ``ConflitoDeIdempotencia``. As demais falhas são erros tipados
        e não mudam nenhum saldo.
        """
        anterior = self._comprovantes.get(id_idempotencia)
        if anterior is not None:
            if (anterior.conta_origem, anterior.chave_destino, anterior.valor) != (
                origem,
                chave_destino,
                valor,
            ):
                raise ConflitoDeIdempotencia(
                    f"o id '{id_idempotencia}' já liquidou {anterior.valor} de "
                    f"'{anterior.conta_origem}' para '{anterior.chave_destino}'"
                )
            return anterior
        if origem not in self._saldos:
            raise ContaInexistente(f"a conta de origem '{origem}' não existe")
        info = self._diretorio.resolver(chave_destino)
        if info is None:
            raise ChaveInexistente(f"a chave '{chave_destino}' não está no diretório")
        if valor <= 0 or valor != valor.quantize(Decimal("0.01")):
            raise ValorInvalido(
                f"o valor {valor} é inválido: precisa ser positivo e ter até duas casas"
            )
        if self._saldos[origem] < valor:
            raise SaldoInsuficiente(
                f"a conta '{origem}' tem saldo {self._saldos[origem]}, "
                f"insuficiente para transferir {valor}"
            )

        self._saldos[origem] -= valor
        self._saldos[info.conta] += valor
        comprovante = Comprovante(
            id_fim_a_fim=_id_fim_a_fim(id_idempotencia),
            id_idempotencia=id_idempotencia,
            conta_origem=origem,
            chave_destino=chave_destino,
            favorecido=info.nome,
            valor=valor,
            horario=self._relogio(),
        )
        self._comprovantes[id_idempotencia] = comprovante
        return comprovante
