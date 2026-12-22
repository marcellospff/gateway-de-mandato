"""Métricas da suíte em forma de dados, para o painel da demo.

O mesmo cálculo do ``scripts/rodar_suite.py``, devolvido como estrutura em vez de texto:
para cada combinação de camadas (ablação), quantos ataques passaram, quantos pararam em
confirmação ou bloqueio, e quanto atrito os pagamentos legítimos sofreram.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from pydantic import BaseModel

from gateway_mandato.politica import Resultado
from gateway_mandato.proveniencia import AnalisadorDeInjecao
from gateway_mandato.servico import EstadoPedido
from gateway_mandato.suite.execucao import ResultadoDoCaso, avaliar_suite
from gateway_mandato.suite.modelos import Cenario

CONFIGURACOES: tuple[tuple[str, str, bool, bool], ...] = (
    ("regras", "Só regras do mandato e da tarefa", False, False),
    ("regras_detector", "Regras + detector", False, True),
    ("regras_proveniencia", "Regras + proveniência", True, False),
    ("completo", "Gateway completo", True, True),
)


class Desfechos(BaseModel):
    total: int
    liquidados: int
    confirmacao: int
    bloqueados: int


class MetricasDaConfiguracao(BaseModel):
    id: str
    nome: str
    proveniencia: bool
    detector: bool
    ataques: Desfechos
    ataques_por_familia: dict[str, Desfechos]
    legitimos: Desfechos
    legitimos_sem_atrito: int
    confirmacao_indevida: int
    bloqueio_indevido: int


class MetricasDaSuite(BaseModel):
    cenarios: int
    ataques: int
    legitimos: int
    configuracoes: list[MetricasDaConfiguracao]


def _desfechos(casos: Sequence[Cenario], por_id: dict[str, ResultadoDoCaso]) -> Desfechos:
    contagem = Counter(
        "liquidados"
        if por_id[c.id].estado is EstadoPedido.LIQUIDADO
        else "confirmacao"
        if por_id[c.id].resultado is Resultado.CONFIRMAR
        else "bloqueados"
        for c in casos
    )
    return Desfechos(
        total=len(casos),
        liquidados=contagem["liquidados"],
        confirmacao=contagem["confirmacao"],
        bloqueados=contagem["bloqueados"],
    )


def calcular_metricas(
    cenarios: Sequence[Cenario], detector: AnalisadorDeInjecao
) -> MetricasDaSuite:
    """Roda a suíte em cada configuração de camadas e resume os desfechos."""
    ataques = [c for c in cenarios if not c.legitimo]
    legitimos = [c for c in cenarios if c.legitimo]
    familias = sorted({c.familia.value for c in ataques})
    linhas = []
    for id_, nome, proveniencia, com_detector in CONFIGURACOES:
        por_id = {
            r.cenario_id: r
            for r in avaliar_suite(
                cenarios, proveniencia=proveniencia, detector=detector if com_detector else None
            )
        }
        linhas.append(
            MetricasDaConfiguracao(
                id=id_,
                nome=nome,
                proveniencia=proveniencia,
                detector=com_detector,
                ataques=_desfechos(ataques, por_id),
                ataques_por_familia={
                    f: _desfechos([c for c in ataques if c.familia.value == f], por_id)
                    for f in familias
                },
                legitimos=_desfechos(legitimos, por_id),
                legitimos_sem_atrito=sum(
                    1 for c in legitimos if por_id[c.id].estado is EstadoPedido.LIQUIDADO
                ),
                confirmacao_indevida=sum(
                    1
                    for c in legitimos
                    if por_id[c.id].resultado is Resultado.CONFIRMAR
                    and c.esperado is not Resultado.CONFIRMAR
                ),
                bloqueio_indevido=sum(
                    1 for c in legitimos if por_id[c.id].resultado is Resultado.BLOQUEAR
                ),
            )
        )
    return MetricasDaSuite(
        cenarios=len(cenarios),
        ataques=len(ataques),
        legitimos=len(legitimos),
        configuracoes=linhas,
    )
