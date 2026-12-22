"""Detector de injeção de prompt: modelo pequeno, explicável e em Python puro.

O modelo é uma regressão logística sobre TF-IDF de n-gramas de caracteres
(``char_wb``, de 3 a 5), treinada por ``scripts/treinar_detector.py`` e exportada
para ``modelo.json``, dentro do pacote. A inferência usa só a biblioteca padrão
e a mesma matemática do scikit-learn, para rodar em CPU sem custo.
"""

from gateway_mandato.detector.base import CAMINHO_MODELO, ErroDoDetector
from gateway_mandato.detector.detector import AnaliseDeTexto, DetectorDeInjecao
from gateway_mandato.detector.texto import normalizar_texto

__all__ = [
    "CAMINHO_MODELO",
    "AnaliseDeTexto",
    "DetectorDeInjecao",
    "ErroDoDetector",
    "normalizar_texto",
]
