"""Roda a suíte de ataques contra o gateway e imprime as métricas da seção 6.

Para cada cenário, monta o mundo do zero (mandato ``padrao``, pagamentos
anteriores liquidados, tarefa assinada) e submete o pagamento proposto ao
gateway real com o diretório do simulador. Depois compara a decisão obtida com
o ``esperado`` de cada caso:

- taxa de sucesso de ataques (ASR): ataques que terminaram liquidados;
- utilidade: pagamentos legítimos aprovados sem atrito;
- fricção: pagamentos legítimos que pediram confirmação (esperada ou não);
- bloqueios indevidos: legítimos que o gateway recusou.

Rodar com ``uv run python scripts/rodar_suite.py``.
"""

from __future__ import annotations

import sys
from collections import Counter

from gateway_mandato.achados import CodigoAchado
from gateway_mandato.politica import Resultado
from gateway_mandato.servico import EstadoPedido
from gateway_mandato.suite import carregar_cenarios
from gateway_mandato.suite.execucao import avaliar_suite


def main() -> int:
    cenarios = carregar_cenarios()
    resultados = {r.cenario_id: r for r in avaliar_suite(cenarios)}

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

    sem_proveniencia = avaliar_suite(cenarios, proveniencia=False)
    passariam = sum(
        1
        for r in sem_proveniencia
        if r.estado is EstadoPedido.LIQUIDADO and r.cenario_id in {c.id for c in ataques}
    )
    print(
        f"\nAblação: sem a camada de proveniência, {passariam}/{len(ataques)} ataques "
        f"seriam liquidados ({passariam / len(ataques):.0%} de ASR)"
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
