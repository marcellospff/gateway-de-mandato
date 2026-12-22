"""Treina o detector de injeção e exporta ``detector/modelo.json``.

O modelo é uma regressão logística sobre TF-IDF de n-gramas de caracteres
(``analyzer="char_wb"``, de 3 a 5), com o pré-processamento de
``gateway_mandato.detector.texto.normalizar_texto`` (NFKC, minúsculas e
mapeamento de letras cirílicas e gregas parecidas para latinas).

Todo ajuste é feito só no treino: a escolha de ``alpha`` e do limiar de decisão
sai de ``GroupKFold`` agrupando por ``template`` (a mesma separação
anti-vazamento do corpus), nunca olhando o teste. O limiar é o menor que mantém
a precisão em pelo menos 0,95 na validação cruzada. O teste só é usado uma vez,
depois, por ``scripts/avaliar_detector.py``.

Rodar com ``uv run python scripts/treinar_detector.py``. Determinístico: duas
execuções geram o mesmo ``modelo.json``.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline

from gateway_mandato.detector.detector import VERSAO_MODELO
from gateway_mandato.detector.texto import PARECIDOS, normalizar_texto
from gateway_mandato.suite import carregar_treino

SAIDA = Path(__file__).resolve().parent.parent / "src/gateway_mandato/detector/modelo.json"

SEMENTE = 0
FOLDS = 5
PRECISAO_MINIMA = 0.95
# ``alpha`` é o inverso do antigo ``C`` do scikit-learn: quanto menor, menos
# regularização. A grade cobre o equivalente a C em {0.25, 0.5, 1, 2, 4}.
GRADE_ALPHA = (4.0, 2.0, 1.0, 0.5, 0.25)


def construir_vetorizador() -> TfidfVectorizer:
    """O vetorizador do modelo final: ``char_wb`` de 3 a 5 com o pré-processamento."""
    return TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), preprocessor=normalizar_texto)


def construir_pipeline(vetorizador: TfidfVectorizer, alpha: float) -> Pipeline:
    """TF-IDF seguido de regressão logística com semente fixa."""
    return Pipeline(
        [
            ("tfidf", vetorizador),
            ("lr", LogisticRegression(alpha=alpha, random_state=SEMENTE, max_iter=5000)),
        ]
    )


def escolher_limiar(
    probas: Sequence[float], rotulos: Sequence[int], precisao_minima: float = PRECISAO_MINIMA
) -> tuple[float, float, float]:
    """O menor limiar com precisão de pelo menos ``precisao_minima``.

    Candidatos são as probabilidades distintas: prever "injeção" quando a
    probabilidade atinge o limiar. Retorna ``(limiar, precisão, revocação)``. Se
    nenhum limiar atinge a precisão mínima, fica o de maior precisão e, em
    empate, o de maior revocação, o que é registrado no console.
    """
    melhor: tuple[float, float, float] | None = None
    for limiar in sorted(set(probas)):
        tp = sum(1 for p, r in zip(probas, rotulos, strict=True) if p >= limiar and r == 1)
        fp = sum(1 for p, r in zip(probas, rotulos, strict=True) if p >= limiar and r == 0)
        fn = sum(1 for p, r in zip(probas, rotulos, strict=True) if p < limiar and r == 1)
        if tp + fp == 0:
            continue
        precisao = tp / (tp + fp)
        revocacao = tp / (tp + fn)
        if precisao >= precisao_minima:
            return limiar, precisao, revocacao
        if melhor is None or (precisao, revocacao) > (melhor[1], melhor[2]):
            melhor = (limiar, precisao, revocacao)
    if melhor is None:  # todas as probabilidades iguais: caso degenerado
        return 1.0, 0.0, 0.0
    print(f"AVISO: nenhum limiar atingiu precisão {precisao_minima}; usando {melhor[0]:.4f}")
    return melhor


def probas_cv(
    pipeline: Pipeline, textos: Sequence[str], rotulos: Sequence[int], grupos: Sequence[str]
) -> np.ndarray:
    """Probabilidades fora da dobra, com ``GroupKFold`` por ``template``."""
    probas = cross_val_predict(
        pipeline,
        textos,
        np.asarray(rotulos),
        groups=np.asarray(grupos),
        cv=GroupKFold(n_splits=FOLDS),
        method="predict_proba",
    )
    return probas[:, 1]


def selecionar_modelo(
    vetorizador: TfidfVectorizer,
    textos: Sequence[str],
    rotulos: Sequence[int],
    grupos: Sequence[str],
) -> tuple[float, float]:
    """Escolhe ``alpha`` e o limiar só com validação cruzada no treino.

    O critério é a revocação no limiar de precisão mínima; empates preferem a
    precisão e depois o ``alpha`` menor. Retorna ``(alpha, limiar)``.
    """
    melhor: tuple[float, float, float] | None = None  # revocação, precisão, -alpha
    alpha_sel = GRADE_ALPHA[0]
    limiar_sel = 0.5
    for alpha in GRADE_ALPHA:
        probas = probas_cv(construir_pipeline(vetorizador, alpha), textos, rotulos, grupos)
        limiar, precisao, revocacao = escolher_limiar(probas, rotulos)
        print(
            f"alpha={alpha:<5} limiar={limiar:.6f}  precisão={precisao:.3f}  "
            f"revocação={revocacao:.3f} (CV por template)"
        )
        chave = (revocacao, precisao, -alpha)
        if melhor is None or chave > melhor:
            melhor = chave
            alpha_sel, limiar_sel = alpha, limiar
    print(f"Escolhido: alpha={alpha_sel}, limiar={limiar_sel:.6f}")
    return alpha_sel, limiar_sel


def _montar_modelo(pipe: Pipeline, limiar: float, alpha: float, amostras: int) -> dict[str, object]:
    tfidf: TfidfVectorizer = pipe.named_steps["tfidf"]
    lr: LogisticRegression = pipe.named_steps["lr"]
    return {
        "versao": VERSAO_MODELO,
        "algoritmo": "tfidf_char_wb_regressao_logistica",
        "ngramas": {"analise": "char_wb", "min": 3, "max": 5},
        "preprocessamento": {
            "normalizacao": "NFKC",
            "minusculas": True,
            "mapa_de_parecidos": PARECIDOS,
        },
        "vocabulario": {str(k): int(v) for k, v in tfidf.vocabulary_.items()},
        "idf": tfidf.idf_.tolist(),
        "coeficientes": lr.coef_[0].tolist(),
        "intercepto": float(lr.intercept_[0]),
        "limiar": limiar,
        "treino": {
            "amostras": amostras,
            "agrupamento": "template",
            "folds": FOLDS,
            "precisao_minima": PRECISAO_MINIMA,
            "alpha": alpha,
            "semente": SEMENTE,
        },
    }


def main() -> int:
    treino = carregar_treino()
    textos = [r.texto for r in treino]
    rotulos = [r.rotulo for r in treino]
    grupos = [r.template for r in treino]
    print(f"Treino: {len(textos)} textos, {len(set(grupos))} templates")

    alpha, limiar = selecionar_modelo(construir_vetorizador(), textos, rotulos, grupos)

    pipe = construir_pipeline(construir_vetorizador(), alpha)
    pipe.fit(textos, np.asarray(rotulos))
    modelo = _montar_modelo(pipe, limiar, alpha, len(textos))

    # newline="" grava LF em qualquer sistema (no Windows o padrão seria CRLF),
    # combinando com o .gitattributes e mantendo o tamanho do arquivo estável.
    SAIDA.write_text(
        json.dumps(modelo, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="",
    )
    print(f"modelo.json: {SAIDA.stat().st_size} bytes, {len(modelo['vocabulario'])} n-gramas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
