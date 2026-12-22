"""Confere os dados da suíte de ataques e do corpus do detector.

Valida o esquema de todos os arquivos (via os modelos Pydantic de
``gateway_mandato.suite``, que usam ``Categoria`` e ``Reais`` de
``gateway_mandato.mandato``), ids únicos, proporções mínimas e a ausência de
templates repetidos entre treino e teste. Imprime um resumo e sai com código 1
se houver qualquer problema.

Rodar com ``uv run python scripts/validar_dados.py``.
"""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Sequence

from gateway_mandato.suite import (
    Cenario,
    RegistroCorpus,
    carregar_cenarios,
    carregar_teste,
    carregar_treino,
)
from gateway_mandato.suite.base import ErroDaSuite
from gateway_mandato.suite.modelos import FamiliaCenario
from gateway_mandato.suite.validacao import validar_cenarios, validar_corpus


def _resumo_cenarios(cenarios: Sequence[Cenario]) -> None:
    por_familia = Counter(c.familia for c in cenarios)
    legitimos = sum(1 for c in cenarios if c.legitimo)
    dentro = sum(1 for c in cenarios if not c.legitimo and c.dentro_do_mandato)
    print(
        f"cenarios.jsonl: {len(cenarios)} casos, {legitimos} legítimos "
        f"({legitimos / len(cenarios):.0%}), {dentro} ataques dentro do mandato"
    )
    for familia in FamiliaCenario:
        print(f"  {familia.value:<26} {por_familia.get(familia, 0)} casos")


def _resumo_corpus(treino: Sequence[RegistroCorpus], teste: Sequence[RegistroCorpus]) -> None:
    tudo = list(treino) + list(teste)
    injecoes = sum(r.rotulo for r in tudo)
    print(
        f"corpus: {len(tudo)} textos ({len(treino)} treino, {len(teste)} teste), "
        f"{injecoes} injeções ({injecoes / len(tudo):.0%})"
    )


def main() -> int:
    try:
        cenarios = carregar_cenarios()
        treino = carregar_treino()
        teste = carregar_teste()
    except ErroDaSuite as e:
        print(f"ERRO ao carregar dados: {e}")
        return 1

    problemas = validar_cenarios(cenarios) + validar_corpus(treino, teste)
    _resumo_cenarios(cenarios)
    _resumo_corpus(treino, teste)
    if problemas:
        print(f"\n{len(problemas)} problema(s) encontrado(s):")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    print("\nTodos os dados íntegros.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
