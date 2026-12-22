"""Vetorização TF-IDF de n-gramas de caracteres, igual ao scikit-learn.

Réplica fiel de ``TfidfVectorizer(analyzer="char_wb", ngram_range=(n_min, n_max))``
mais a matemática de ``TfidfTransformer``: idf suavizado ``ln((1 + n) / (1 + df)) + 1``
e normalização L2 por documento. Só biblioteca padrão, sem numpy, scipy ou
scikit-learn: a paridade com o scikit-learn é conferida por ``tests/test_detector.py``.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence

_ESPACOS = re.compile(r"\s+")


def extrair_ngramas(texto: str, n_min: int, n_max: int) -> list[str]:
    """Extrai n-gramas de caracteres dentro de cada palavra, como o ``char_wb``.

    Espaços são colapsados, cada palavra é cercada por espaços e fatiada em todas
    as janelas de ``n_min`` a ``n_max`` caracteres. Palavras curtas demais para um
    ``n`` são emitidas uma única vez, como o scikit-learn faz.
    """
    texto = _ESPACOS.sub(" ", texto)
    ngramas = []
    for palavra in texto.split():
        palavra = " " + palavra + " "
        tamanho = len(palavra)
        for n in range(n_min, n_max + 1):
            pos = 0
            ngramas.append(palavra[pos : pos + n])
            while pos + n < tamanho:
                pos += 1
                ngramas.append(palavra[pos : pos + n])
            if pos == 0:  # palavra menor que n: emitida uma vez só
                break
    return ngramas


def vetorizar(
    texto_normalizado: str,
    vocabulario: Mapping[str, int],
    idf: Sequence[float],
    n_min: int,
    n_max: int,
) -> dict[int, float]:
    """Vetor TF-IDF esparço de um documento já normalizado, com norma L2.

    Recebe o texto depois de ``normalizar_texto``: quem chama é responsável pelo
    pré-processamento, para que treino e inferência usem exatamente o mesmo.
    """
    contagens: Counter[int] = Counter()
    for ngrama in extrair_ngramas(texto_normalizado, n_min, n_max):
        indice = vocabulario.get(ngrama)
        if indice is not None:
            contagens[indice] += 1
    if not contagens:
        return {}
    vetor = {i: contagem * idf[i] for i, contagem in contagens.items()}
    norma = math.sqrt(sum(valor * valor for valor in vetor.values()))
    return {i: valor / norma for i, valor in vetor.items()}
