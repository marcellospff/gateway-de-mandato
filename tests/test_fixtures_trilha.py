"""As fixtures de web/ precisam estar em dia com o gerador.

Regenera em memória o que scripts/gerar_fixtures_trilha.py gravaria e compara byte
a byte com o repositório. Se este teste falhar, rode ``uv run python
scripts/gerar_fixtures_trilha.py`` e revise o diff.
"""

from __future__ import annotations

from scripts.gerar_fixtures_trilha import PASTA_FIXTURES, gerar_fixtures


def test_fixtures_estao_atualizadas() -> None:
    for nome, texto in gerar_fixtures().items():
        caminho = PASTA_FIXTURES / nome
        assert caminho.is_file(), f"fixture ausente: {nome}"
        assert caminho.read_bytes() == texto.encode("utf-8"), f"fixture desatualizada: {nome}"
