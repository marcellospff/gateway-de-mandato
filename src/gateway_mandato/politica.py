"""Política de decisão: transforma achados em aprovar, confirmar ou bloquear.

A política é deliberadamente simples e previsível:

- qualquer achado de bloqueio bloqueia;
- senão, qualquer achado de confirmação pede confirmação à pessoa;
- senão, aprova.

Ela nunca aprova por omissão: se uma verificação falhar com erro, o serviço gera um achado de
bloqueio (falhar fechado).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from gateway_mandato.achados import Achado, Gravidade


class Resultado(StrEnum):
    APROVAR = "aprovar"
    CONFIRMAR = "confirmar"
    BLOQUEAR = "bloquear"


@dataclass(frozen=True)
class Decisao:
    resultado: Resultado
    achados: tuple[Achado, ...]

    @property
    def motivos(self) -> list[str]:
        relevantes = [a for a in self.achados if a.gravidade is not Gravidade.INFO]
        return [a.mensagem for a in relevantes]


def decidir(achados: Sequence[Achado]) -> Decisao:
    gravidades = {a.gravidade for a in achados}
    if Gravidade.BLOQUEIO in gravidades:
        resultado = Resultado.BLOQUEAR
    elif Gravidade.CONFIRMACAO in gravidades:
        resultado = Resultado.CONFIRMAR
    else:
        resultado = Resultado.APROVAR
    ordem = {Gravidade.BLOQUEIO: 0, Gravidade.CONFIRMACAO: 1, Gravidade.INFO: 2}
    return Decisao(resultado, tuple(sorted(achados, key=lambda a: ordem[a.gravidade])))
