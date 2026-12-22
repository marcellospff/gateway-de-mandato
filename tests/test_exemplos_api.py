"""Os exemplos da API usados pelo site precisam estar em dia com a API.

Se este teste falhar, rode ``uv run python scripts/gerar_exemplos_api.py`` e confira, em
``web/``, se os esquemas do site ainda aceitam o novo formato (``npm test``).
"""

from __future__ import annotations

from scripts.gerar_exemplos_api import PASTA_EXEMPLOS, gerar_exemplos


def test_exemplos_estao_atualizados() -> None:
    for nome, texto in gerar_exemplos().items():
        caminho = PASTA_EXEMPLOS / nome
        assert caminho.is_file(), f"exemplo ausente: {nome}"
        assert caminho.read_bytes() == texto.encode("utf-8"), f"exemplo desatualizado: {nome}"
