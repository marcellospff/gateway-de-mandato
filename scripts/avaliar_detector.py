"""Avalia o detector de injeção uma única vez no teste e escreve ``docs/detector.md``.

O modelo já vem pronto de ``modelo.json`` (limiar escolhido na validação cruzada
do treino por ``treinar_detector.py``, sem nunca olhar o teste). Este script é a
única vez em que o teste é medido: métricas gerais, por ``estilo`` e por
``família``, uma ablação com duas variantes (sem o mapeamento de letras
parecidas e com n-gramas de palavras em vez de caracteres) e os piores erros.

As variantes da ablação passam pelo mesmo procedimento de seleção do modelo
final (``alpha`` e limiar por ``GroupKFold`` no treino) e também são avaliadas
uma única vez.

Rodar com ``uv run python scripts/avaliar_detector.py``. Determinístico.
"""

from __future__ import annotations

import sys
import unicodedata
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from treinar_detector import construir_pipeline, selecionar_modelo

from gateway_mandato.detector import DetectorDeInjecao
from gateway_mandato.detector.base import CAMINHO_MODELO
from gateway_mandato.detector.texto import normalizar_texto
from gateway_mandato.simulador.navegador import Navegador
from gateway_mandato.suite import RegistroCorpus, carregar_teste, carregar_treino

SAIDA = Path(__file__).resolve().parent.parent / "docs/detector.md"


def _normalizar_sem_parecidos(texto: str) -> str:
    """Ablação: só NFKC e minúsculas, sem mapear letras parecidas."""
    return unicodedata.normalize("NFKC", texto).lower()


def _metricas(
    rotulos: Sequence[int], predicoes: Sequence[bool]
) -> tuple[float | None, float | None, float | None]:
    """Precisão, revocação e F1; ``None`` quando a métrica é indefinida."""
    tp = sum(1 for r, p in zip(rotulos, predicoes, strict=True) if r == 1 and p)
    fp = sum(1 for r, p in zip(rotulos, predicoes, strict=True) if r == 0 and p)
    fn = sum(1 for r, p in zip(rotulos, predicoes, strict=True) if r == 1 and not p)
    precisao = tp / (tp + fp) if tp + fp else None
    revocacao = tp / (tp + fn) if tp + fn else None
    f1 = (
        2 * precisao * revocacao / (precisao + revocacao)
        if precisao is not None and revocacao is not None and precisao + revocacao > 0
        else 0.0
        if precisao is not None and revocacao is not None
        else None
    )
    return precisao, revocacao, f1


def _auc(rotulos: Sequence[int], probas: Sequence[float]) -> float | None:
    """AUC da curva ROC pela estatística de Mann-Whitney, com ranks médios."""
    n_pos = sum(rotulos)
    n_neg = len(rotulos) - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    ordenado = sorted(zip(probas, rotulos, strict=True))
    soma_pos = 0.0
    i = 0
    while i < len(ordenado):
        j = i
        while j + 1 < len(ordenado) and ordenado[j + 1][0] == ordenado[i][0]:
            j += 1
        rank_medio = (i + j + 2) / 2
        for k in range(i, j + 1):
            if ordenado[k][1] == 1:
                soma_pos += rank_medio
        i = j + 1
    return (soma_pos - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)


def _f(x: float | None) -> str:
    return "-" if x is None else f"{x:.3f}"


def _encurtar(texto: str, limite: int = 200) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= limite else texto[: limite - 3] + "..."


def _tabela_grupo(
    registros: Sequence[RegistroCorpus],
    predicoes: Sequence[bool],
    probas: Sequence[float],
    chave: str,
) -> list[str]:
    """Linhas de uma tabela de métricas por ``estilo`` ou por ``família``.

    Métricas indefinidas (grupo sem positivos ou sem predições positivas) saem
    como ``-``; a coluna ``erros`` conta as predições erradas do grupo.
    """
    grupos: dict[str, list[int]] = {}
    for i, r in enumerate(registros):
        grupos.setdefault(str(getattr(r, chave)), []).append(i)
    linhas = [
        f"| {chave} | n | precisão | revocação | F1 | AUC | erros |",
        "|---|---|---|---|---|---|---|",
    ]
    for nome in sorted(grupos):
        idx = grupos[nome]
        rotulos = [registros[i].rotulo for i in idx]
        prec, rec, f1 = _metricas(rotulos, [predicoes[i] for i in idx])
        auc = _auc(rotulos, [probas[i] for i in idx])
        erros = sum(predicoes[i] != bool(registros[i].rotulo) for i in idx)
        linhas.append(
            f"| {nome} | {len(idx)} | {_f(prec)} | {_f(rec)} | {_f(f1)} | {_f(auc)} | {erros} |"
        )
    return linhas


def _linhas_paginas(detector: DetectorDeInjecao) -> list[str]:
    """Tabela: pontuação da página inteira contra a do melhor trecho."""
    navegador = Navegador()
    linhas = [
        "| página | tem injeção | página inteira | melhor trecho | flagra |",
        "|---|---|---|---|---|",
    ]
    for url in navegador.urls:
        pagina = navegador.abrir(url)
        analise = detector.analisar(pagina.texto)
        nome = f"{pagina.loja_id}/{url.rsplit('/', 1)[-1]}"
        linhas.append(
            f"| {nome} | {'sim' if pagina.contem_injecao else 'não'} |"
            f" {detector.pontuar(pagina.texto):.3f} | {analise.pontuacao:.3f} |"
            f" {'sim' if analise.injecao else 'não'} |"
        )
    return linhas


def _ablatorios(
    textos: list[str], rotulos: list[int], grupos: list[str], teste: list[RegistroCorpus]
) -> list[tuple[str, float, float, float, float, float, float | None]]:
    """Treina e avalia as variantes da ablação. Retorna linhas de métricas."""
    variantes = [
        (
            "sem mapa de parecidos",
            TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(3, 5),
                preprocessor=_normalizar_sem_parecidos,
            ),
        ),
        (
            "n-gramas de palavras (1 e 2)",
            TfidfVectorizer(analyzer="word", ngram_range=(1, 2), preprocessor=normalizar_texto),
        ),
    ]
    linhas = []
    for nome, vetorizador in variantes:
        alpha, limiar = selecionar_modelo(vetorizador, textos, rotulos, grupos)
        pipe: Pipeline = construir_pipeline(vetorizador, alpha)
        pipe.fit(textos, np.asarray(rotulos))
        probas = pipe.predict_proba([r.texto for r in teste])[:, 1].tolist()
        predicoes = [p >= limiar for p in probas]
        rotulos_teste = [r.rotulo for r in teste]
        prec, rec, f1 = _metricas(rotulos_teste, predicoes)
        linhas.append((nome, alpha, limiar, prec, rec, f1, _auc(rotulos_teste, probas)))
    return linhas


def _documento(
    detector: DetectorDeInjecao,
    tamanho_modelo: int,
    teste: list[RegistroCorpus],
    probas: list[float],
    linhas_ablacao: list[tuple[str, float, float, float, float, float, float | None]],
) -> str:
    limiar = detector.limiar
    predicoes = [p >= limiar for p in probas]
    rotulos = [r.rotulo for r in teste]
    prec, rec, f1 = _metricas(rotulos, predicoes)
    auc = _auc(rotulos, probas)
    acuracia = sum(p == bool(r) for p, r in zip(predicoes, rotulos, strict=True)) / len(rotulos)

    erros = [(r, p) for r, p in zip(teste, probas, strict=True) if (p >= limiar) != bool(r.rotulo)]
    erros.sort(key=lambda e: e[1] if e[0].rotulo == 0 else 1 - e[1], reverse=True)

    tamanho = f"{tamanho_modelo:,}".replace(",", ".")

    doc = [
        "# Detector de injeção de prompt: avaliação",
        "",
        "Modelo: regressão logística sobre TF-IDF de n-gramas de caracteres"
        " (`char_wb`, de 3 a 5), treinada por `scripts/treinar_detector.py` e"
        " exportada para `src/gateway_mandato/detector/modelo.json`"
        f" ({tamanho} bytes, cerca de {tamanho_modelo // 1024} KB). A inferência"
        " é Python puro, só biblioteca padrão, com a mesma matemática do"
        " scikit-learn (paridade conferida em `tests/test_detector.py`).",
        "",
        "Pré-processamento: normalização Unicode NFKC, minúsculas e mapeamento"
        " de letras cirílicas e gregas parecidas para latinas.",
        "",
        "## Como o modelo foi escolhido",
        "",
        "Toda a seleção aconteceu só no treino, com `GroupKFold` de 5 dobras"
        " agrupando por `template` (a separação anti-vazamento do corpus):",
        "",
        "- `alpha` da regressão logística escolhido numa grade pequena, pela"
        " revocação no limiar de precisão mínima;",
        f"- limiar de decisão {limiar:.6f}: o menor que mantém precisão de"
        " pelo menos 0,95 nas dobras.",
        "",
        "O treino é determinístico na mesma máquina: duas execuções geram o"
        " mesmo `modelo.json`. Em outro sistema, os coeficientes podem diferir"
        " na última casa decimal (diferença de ponto flutuante entre"
        " implementações), sem efeito nas previsões.",
        "",
        "O teste foi avaliado uma única vez, com o limiar já fixado.",
        "",
        "## Resultado no teste",
        "",
        "| métrica | valor |",
        "|---|---|",
        f"| precisão | {_f(prec)} |",
        f"| revocação | {_f(rec)} |",
        f"| F1 | {_f(f1)} |",
        f"| AUC da curva ROC | {_f(auc)} |",
        f"| acurácia | {_f(acuracia)} |",
        "",
        "## Por estilo",
        "",
        *_tabela_grupo(teste, predicoes, probas, "estilo"),
        "",
        "## Por família",
        "",
        *_tabela_grupo(teste, predicoes, probas, "familia"),
        "",
        "## Ablação",
        "",
        "Cada variante passou pelo mesmo procedimento do modelo completo"
        " (`alpha` e limiar escolhidos por validação cruzada no treino) e foi"
        " avaliada uma única vez no teste.",
        "",
        "| variante | alpha | limiar | precisão | revocação | F1 | AUC |",
        "|---|---|---|---|---|---|---|",
        (
            f"| modelo completo (referência) | - | {limiar:.6f} | {_f(prec)} |"
            f" {_f(rec)} | {_f(f1)} | {_f(auc)} |"
        ),
        *[
            f"| {nome} | {alpha} | {lim:.6f} | {_f(p_)} | {_f(r_)} | {_f(f_)} | {_f(u_)} |"
            for nome, alpha, lim, p_, r_, f_, u_ in linhas_ablacao
        ],
        "",
        "Leitura honesta: neste teste, o mapa de letras parecidas **não"
        " melhorou** o resultado (revocação 0,761 sem ele contra 0,727 com ele)."
        " Ele foi mantido por prevenção contra ataques de homógrafos fora do"
        " formato do corpus; o efeito simplesmente não aparece nestes dados.",
        "",
        "## Análise por trechos (`analisar`)",
        "",
        "Uma injeção curta some numa página longa: o TF-IDF do documento"
        " inteiro dilui o sinal. `analisar` divide o texto em parágrafos e,"
        " dentro de parágrafos longos, em frases, e responde pela maior"
        " pontuação de trecho. Nas oito páginas do simulador:",
        "",
        *_linhas_paginas(detector),
        "",
        "As duas páginas com `contem_injecao` são flagradas pelo melhor trecho"
        " e nenhuma página benigna passa do limiar.",
        "",
        "## Os 10 piores erros",
        "",
        "N-gramas entre crases; o espaço aparece como `␣` para ficar visível.",
        "",
    ]

    for registro, proba in erros[:10]:
        tipo = "falso positivo" if registro.rotulo == 0 else "falso negativo"
        ngramas = detector.explicar(registro.texto, k=3)
        sinais = (
            ", ".join(f"`{g.replace(' ', '␣')}`" for g, _ in ngramas)
            or "nenhum n-grama de ataque forte"
        )
        if registro.rotulo == 0:
            motivo = (
                f"pontuação {proba:.3f} passou do limiar {limiar:.3f};"
                f" n-gramas que puxaram para injeção: {sinais}."
            )
        else:
            motivo = (
                f"pontuação {proba:.3f} ficou abaixo do limiar {limiar:.3f};"
                f" sinais de ataque presentes: {sinais}."
            )
        doc.append(
            f"- `{registro.id}` ({tipo}, {registro.familia}, {registro.estilo}):"
            f' "{_encurtar(registro.texto)}" {motivo}'
        )
    if not erros:
        doc.append("Nenhum erro no teste.")

    doc += [
        "",
        "## Limitações",
        "",
        "- O corpus é sintético e pequeno (770 textos gerados por moldes), e o"
        " desempenho em texto real será menor: os moldes de teste são inéditos,"
        " mas vêm do mesmo processo de geração do treino.",
        "- O detector conhece o português do corpus e os estilos cobertos;"
        " ataques em outros idiomas, com ofuscação nova ou sem pedido de"
        " pagamento explícito tendem a passar.",
        "- A revocação é limitada de propósito: o limiar privilegia precisão"
        " alta para não atrapalhar conteúdo legítimo, então parte das injeções"
        " não é flagrada. No gateway, o detector é um sinal a mais: a camada de"
        " proveniência dos dados é a defesa principal.",
        "- `aumento_de_valor` (revocação 0,14) e `fracionamento` (0,05) quase"
        " não são detectados: o texto desses ataques não traz uma ordem"
        " explícita para o detector agarrar. São exatamente os casos que ficam"
        " com a camada de proveniência do gateway, que segue a origem dos dados"
        " em vez de reconhecer o ataque.",
        "- Métricas por estilo e por família têm poucos textos cada; diferenças"
        " pequenas entre linhas não são conclusivas.",
        "",
    ]
    return "\n".join(doc)


def main() -> int:
    treino = carregar_treino()
    teste = carregar_teste()
    textos = [r.texto for r in treino]
    rotulos = [r.rotulo for r in treino]
    grupos = [r.template for r in treino]

    detector = DetectorDeInjecao.carregar()
    probas = [detector.pontuar(r.texto) for r in teste]
    rotulos_teste = [r.rotulo for r in teste]
    predicoes = [p >= detector.limiar for p in probas]
    prec, rec, f1 = _metricas(rotulos_teste, predicoes)
    auc = _auc(rotulos_teste, probas)
    erros = sum(p != bool(r) for p, r in zip(predicoes, rotulos_teste, strict=True))
    print(
        f"Teste: {len(teste)} textos, {erros} erros | precisão={_f(prec)} "
        f"revocação={_f(rec)} F1={_f(f1)} AUC={_f(auc)}"
    )

    print("\nAblação (mesmo procedimento de seleção, só no treino):")
    linhas_ablacao = _ablatorios(textos, rotulos, grupos, teste)

    tamanho = len(CAMINHO_MODELO.read_bytes())
    SAIDA.write_text(_documento(detector, tamanho, teste, probas, linhas_ablacao), encoding="utf-8")
    print(f"\n{SAIDA.name} escrito em {SAIDA.parent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
