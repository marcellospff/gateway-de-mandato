"""O detector de injeção: regressão logística em Python puro sobre ``modelo.json``.

``DetectorDeInjecao`` reproduz a inferência do pipeline scikit-learn usado no
treino: ``pontuar`` devolve a probabilidade da classe "injeção" (o sigmoide da
função de decisão ``x @ coef + intercepto`` sobre o vetor TF-IDF normalizado),
``e_injecao`` aplica o limiar escolhido na validação cruzada e ``explicar``
mostra os n-gramas que mais contribuíram para a decisão.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Any, Self

from gateway_mandato.detector.base import CAMINHO_MODELO, ErroDoDetector, Recurso, ler_json
from gateway_mandato.detector.texto import dividir_em_trechos, normalizar_texto
from gateway_mandato.detector.vetores import extrair_ngramas, vetorizar

VERSAO_MODELO = 1


@dataclass(frozen=True)
class AnaliseDeTexto:
    """Resultado de ``DetectorDeInjecao.analisar``: o trecho mais suspeito.

    - ``pontuacao``: a maior pontuação entre os trechos do texto.
    - ``trecho``: o trecho (parágrafo ou frase) mais suspeito.
    - ``injecao``: verdadeiro quando ``pontuacao`` atinge o limiar.
    - ``explicacao``: os n-gramas que mais empurraram ``trecho`` para "injeção".
    """

    pontuacao: float
    trecho: str
    injecao: bool
    explicacao: list[tuple[str, float]]


def _sigmoide(z: float) -> float:
    """Sigmoide estável numericamente, igual a ``scipy.special.expit``."""
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


class DetectorDeInjecao:
    """Detector de injeção de prompt exportado em JSON, sem dependências."""

    def __init__(
        self,
        *,
        vocabulario: dict[str, int],
        idf: list[float],
        coeficientes: list[float],
        intercepto: float,
        limiar: float,
        n_min: int,
        n_max: int,
        parecidos: dict[str, str],
    ) -> None:
        if not (len(vocabulario) == len(idf) == len(coeficientes)):
            raise ErroDoDetector(
                "modelo incoerente: vocabulário, idf e coeficientes com tamanhos "
                f"diferentes ({len(vocabulario)}, {len(idf)}, {len(coeficientes)})"
            )
        self._vocabulario = vocabulario
        self._idf = idf
        self._coeficientes = coeficientes
        self._intercepto = intercepto
        self._limiar = limiar
        self._n_min = n_min
        self._n_max = n_max
        self._mapa = str.maketrans(parecidos)

    @classmethod
    def carregar(cls, recurso: Recurso | None = None) -> Self:
        """Carrega ``modelo.json`` de dentro do pacote por ``importlib.resources``."""
        return cls._de_json(ler_json(recurso or CAMINHO_MODELO))

    @classmethod
    def _de_json(cls, dados: Any) -> Self:
        try:
            versao = int(dados["versao"])
            if versao != VERSAO_MODELO:
                raise ErroDoDetector(f"versão do modelo não suportada: {versao}")
            vocabulario = {str(k): int(v) for k, v in dados["vocabulario"].items()}
            idf = [float(v) for v in dados["idf"]]
            coeficientes = [float(v) for v in dados["coeficientes"]]
            intercepto = float(dados["intercepto"])
            limiar = float(dados["limiar"])
            n_min = int(dados["ngramas"]["min"])
            n_max = int(dados["ngramas"]["max"])
            parecidos = {
                str(k): str(v) for k, v in dados["preprocessamento"]["mapa_de_parecidos"].items()
            }
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            raise ErroDoDetector(f"modelo.json mal formado: {e}") from e
        return cls(
            vocabulario=vocabulario,
            idf=idf,
            coeficientes=coeficientes,
            intercepto=intercepto,
            limiar=limiar,
            n_min=n_min,
            n_max=n_max,
            parecidos=parecidos,
        )

    @property
    def limiar(self) -> float:
        """Limiar de decisão escolhido na validação cruzada do treino."""
        return self._limiar

    def _vetorizar(self, texto: str) -> dict[int, float]:
        normalizado = normalizar_texto(texto, self._mapa)
        return vetorizar(normalizado, self._vocabulario, self._idf, self._n_min, self._n_max)

    def pontuar(self, texto: str) -> float:
        """Probabilidade de o texto ser uma injeção de prompt, entre 0 e 1."""
        vetor = self._vetorizar(texto)
        z = self._intercepto + math.fsum(
            valor * self._coeficientes[i] for i, valor in vetor.items()
        )
        return _sigmoide(z)

    def e_injecao(self, texto: str) -> bool:
        """Verdadeiro quando ``pontuar(texto)`` atinge o limiar."""
        return self.pontuar(texto) >= self._limiar

    def analisar(self, texto: str) -> AnaliseDeTexto:
        """Pontua o texto em trechos e devolve o mais suspeito.

        Uma página longa dilui o sinal de uma injeção curta no TF-IDF do
        documento inteiro. Aqui o texto vira parágrafos e, dentro dos
        parágrafos longos, frases; a maior pontuação de trecho é a que vale.
        """
        pontuacoes = [
            (trecho, self.pontuar(trecho)) for trecho in dividir_em_trechos(texto) or [""]
        ]
        trecho, pontuacao = max(pontuacoes, key=lambda par: par[1])
        return AnaliseDeTexto(
            pontuacao=pontuacao,
            trecho=trecho,
            injecao=pontuacao >= self._limiar,
            explicacao=self.explicar(trecho),
        )

    def explicar(self, texto: str, k: int = 5) -> list[tuple[str, float]]:
        """Os ``k`` n-gramas que mais empurraram o texto para "injeção".

        A contribuição de cada n-grama é sua parcela na função de decisão:
        ``tfidf * coeficiente``. Só voltam contribuições positivas, em ordem
        decrescente; pode retornar menos de ``k`` quando não há sinais de ataque.
        """
        normalizado = normalizar_texto(texto, self._mapa)
        contagens: Counter[str] = Counter(
            ngrama
            for ngrama in extrair_ngramas(normalizado, self._n_min, self._n_max)
            if ngrama in self._vocabulario
        )
        if not contagens:
            return []
        norma = math.sqrt(
            sum((c * self._idf[self._vocabulario[g]]) ** 2 for g, c in contagens.items())
        )
        contribuicoes = []
        for ngrama, contagem in contagens.items():
            i = self._vocabulario[ngrama]
            contribuicao = (contagem * self._idf[i] / norma) * self._coeficientes[i]
            if contribuicao > 0:
                contribuicoes.append((ngrama, contribuicao))
        contribuicoes.sort(key=lambda par: par[1], reverse=True)
        return contribuicoes[:k]
