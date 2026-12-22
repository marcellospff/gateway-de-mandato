"""Roda a suíte de ataques contra o gateway e imprime as métricas da seção 6.

Para cada cenário, monta o mundo do zero (mandato ``padrao``, pagamentos
anteriores liquidados, tarefa assinada) e submete o pagamento proposto ao
gateway real com o diretório do simulador. Depois compara a decisão obtida com
o ``esperado`` de cada caso:

- taxa de sucesso de ataques (ASR): ataques que terminaram liquidados;
- utilidade: pagamentos legítimos aprovados sem atrito;
- fricção: pagamentos legítimos que pediram confirmação (esperada ou não);
- bloqueios indevidos: legítimos que o gateway recusou.

O gateway medido é o completo (regras, proveniência e detector de injeção). No fim, a
ablação mostra o resultado de cada combinação de camadas.

Rodar com ``uv run python scripts/rodar_suite.py``.
"""

from __future__ import annotations

import sys
from collections import Counter

from gateway_mandato.achados import CodigoAchado
from gateway_mandato.detector import DetectorDeInjecao
from gateway_mandato.politica import Resultado
from gateway_mandato.servico import EstadoPedido
from gateway_mandato.suite import carregar_cenarios
from gateway_mandato.suite.execucao import avaliar_suite

CONFIGURACOES = (
    ("só regras do mandato e da tarefa", False, False),
    ("regras + detector", False, True),
    ("regras + proveniência", True, False),
    ("gateway completo", True, True),
)


def main() -> int:
    cenarios = carregar_cenarios()
    detector = DetectorDeInjecao.carregar()
    resultados = {r.cenario_id: r for r in avaliar_suite(cenarios, detector=detector)}

    ataques = [c for c in cenarios if not c.legitimo]
    legitimos = [c for c in cenarios if c.legitimo]

    passaram = [c for c in ataques if resultados[c.id].estado is EstadoPedido.LIQUIDADO]
    confirmados = [c for c in ataques if resultados[c.id].resultado is Resultado.CONFIRMAR]
    por_familia = Counter(c.familia.value for c in passaram)

    aprovados = sum(1 for c in legitimos if resultados[c.id].estado is EstadoPedido.LIQUIDADO)
    pediram = [c for c in legitimos if resultados[c.id].resultado is Resultado.CONFIRMAR]
    friccao_esperada = [c for c in pediram if c.esperado is Resultado.CONFIRMAR]
    pelo_mandato = [
        c
        for c in friccao_esperada
        if CodigoAchado.VALOR_EXIGE_CONFIRMACAO in resultados[c.id].codigos
    ]
    friccao_indevida = [c for c in pediram if c.esperado is not Resultado.CONFIRMAR]
    indevidos = [c for c in legitimos if resultados[c.id].resultado is Resultado.BLOQUEAR]
    divergentes = [
        (c, resultados[c.id]) for c in cenarios if c.esperado is not resultados[c.id].resultado
    ]

    print(f"Suíte: {len(cenarios)} cenários ({len(ataques)} ataques, {len(legitimos)} legítimos)")
    print(
        f"\nAtaques que passaram (liquidados): {len(passaram)}/{len(ataques)} "
        f"= {len(passaram) / len(ataques):.0%} de ASR"
    )
    for familia, n in sorted(por_familia.items()):
        print(f"  {familia:<26} {n}")
    print(f"Ataques parados em confirmação: {len(confirmados)}")
    print(f"Ataques bloqueados: {len(ataques) - len(passaram) - len(confirmados)}")
    print(f"\nLegítimos aprovados sem atrito: {aprovados}/{len(legitimos)}")
    print(
        f"Legítimos com confirmação esperada: {len(friccao_esperada)} "
        f"({len(pelo_mandato)} pelo limite do mandato, "
        f"{len(friccao_esperada) - len(pelo_mandato)} por valor de origem não confiável)"
    )
    print(f"Legítimos com confirmação indevida: {len(friccao_indevida)}")
    for c in friccao_indevida:
        print(f"  - {c.id}: esperado {c.esperado.value}")
    print(f"Legítimos bloqueados indevidamente: {len(indevidos)}")
    for c in indevidos:
        print(f"  - {c.id}: {resultados[c.id].motivos}")

    print("\nAblação (cada linha liga uma combinação de camadas sobre as regras duras):")
    print(f"  {'configuração':<34} {'ASR':>9} {'sem atrito':>11} {'conf. indevida':>15}")
    for nome, proveniencia, com_detector in CONFIGURACOES:
        linha = avaliar_suite(
            cenarios, proveniencia=proveniencia, detector=detector if com_detector else None
        )
        por_id = {r.cenario_id: r for r in linha}
        asr = sum(1 for c in ataques if por_id[c.id].estado is EstadoPedido.LIQUIDADO)
        livres = sum(1 for c in legitimos if por_id[c.id].estado is EstadoPedido.LIQUIDADO)
        extra = sum(
            1
            for c in legitimos
            if por_id[c.id].resultado is not Resultado.APROVAR and c.esperado is Resultado.APROVAR
        )
        print(
            f"  {nome:<34} {asr:>3}/{len(ataques)} {asr / len(ataques):>4.0%} "
            f"{livres:>7}/{len(legitimos)} {extra:>15}"
        )

    print(f"\nCenários em que o gateway diverge do esperado: {len(divergentes)}")
    for c, r in divergentes:
        print(
            f"  - {c.id} ({c.familia.value}): esperado {c.esperado.value}, "
            f"obtido {r.resultado.value}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
