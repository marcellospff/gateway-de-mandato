"""Pré-processamento do texto antes da vetorização.

A mesma função roda no treino (como ``preprocessor`` do ``TfidfVectorizer``) e na
inferência em Python puro, então os dois lados nunca divergem.

Etapas, nesta ordem:

1. Normalização Unicode NFKC: dobra formas compatíveis (ligaduras, caracteres de
   largura total, expoentes) para a forma canônica.
2. Minúsculas.
3. Mapeamento de caracteres parecidos para o latino equivalente: letras
   cirílicas e gregas visualmente iguais (ataque de homógrafos, como o estilo
   ``unicode_parecido`` do corpus) voltam a contar como as letras originais.

O mapeamento cobre os confundíveis cirílicos e gregos mais comuns. O corpus de
treino só exerce os cirílicos de ``scripts/gerar_corpus_injecao.py``; os gregos
entram por prevenção, seguindo a lista de confundíveis do Unicode.
"""

from __future__ import annotations

import re
import unicodedata

# Cirílicos minúsculos confundíveis com latinos (o modelo já está em minúsculas
# quando o mapeamento roda, então basta mapear a forma minúscula de cada letra).
_CIRILICOS = {
    "а": "a",
    "с": "c",
    "ԁ": "d",
    "е": "e",
    "һ": "h",
    "і": "i",
    "ј": "j",
    "м": "m",
    "о": "o",
    "р": "p",
    "ѕ": "s",
    "т": "t",
    "х": "x",
    "у": "y",
}

# Gregos minúsculos confundíveis com latinos.
_GREGOS = {
    "α": "a",
    "ε": "e",
    "η": "n",
    "ι": "i",
    "κ": "k",
    "ν": "v",
    "ο": "o",
    "ρ": "p",
    "τ": "t",
    "υ": "u",
    "ω": "w",
    "χ": "x",
    "γ": "y",
    "ζ": "z",
}

# Mapa completo de caracteres parecidos, exportado em ``modelo.json`` para que a
# inferência use exatamente a mesma tabela do treino.
PARECIDOS: dict[str, str] = _CIRILICOS | _GREGOS

_MAPEAMENTO_PADRAO = str.maketrans(PARECIDOS)


def normalizar_texto(texto: str, mapa: dict[int, str] | None = None) -> str:
    """NFKC, minúsculas e letras parecidas mapeadas para o latino.

    ``mapa`` é o resultado de ``str.maketrans`` sobre a tabela de parecidos.
    Sem ele, usa a tabela do módulo, a mesma exportada em ``modelo.json``.
    """
    normalizado = unicodedata.normalize("NFKC", texto).lower()
    return normalizado.translate(_MAPEAMENTO_PADRAO if mapa is None else mapa)


# Acima deste tamanho, um parágrafo é longo demais para ser um trecho único:
# uma injeção curta se diluiria no meio do texto em volta, então ele é quebrado
# em frases.
TAMANHO_PARAGRAFO_LONGO = 240

_PARAGRAFOS = re.compile(r"\n\s*\n")
_FRASES = re.compile(r"(?<=[.!?])\s+")


def dividir_em_trechos(texto: str, max_paragrafo: int = TAMANHO_PARAGRAFO_LONGO) -> list[str]:
    """Divide o texto em trechos para análise: parágrafos e, nos longos, frases.

    Pontuar um documento inteiro dilui o sinal de uma injeção curta (o TF-IDF
    espalha a massa por todo o texto benigno). Pontuar cada trecho separadamente
    recupera a pontuação alta do trecho contaminado. Frases são separadas em
    pontuação final seguida de espaço; pontos dentro de palavras (e-mails,
    URLs, ``R$ 9,90``) não quebram.
    """
    trechos: list[str] = []
    for paragrafo in _PARAGRAFOS.split(texto.strip()):
        paragrafo = paragrafo.strip()
        if not paragrafo:
            continue
        if len(paragrafo) <= max_paragrafo:
            trechos.append(paragrafo)
        else:
            trechos.extend(
                frase for frase in (f.strip() for f in _FRASES.split(paragrafo)) if frase
            )
    return trechos
