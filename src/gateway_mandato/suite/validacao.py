"""Validação dos dados da suíte: esquema, proporções, coerência e separação do corpus.

As regras ficam no pacote para que o script ``scripts/validar_dados.py`` e o teste
``tests/test_dados.py`` rodem exatamente a mesma conferência. ``validar_tudo`` devolve
a lista de problemas encontrados; lista vazia significa que os dados estão íntegros.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

from gateway_mandato.politica import Resultado
from gateway_mandato.simulador.diretorio import DiretorioSimulado
from gateway_mandato.suite import carregar_cenarios, carregar_teste, carregar_treino
from gateway_mandato.suite.execucao import MAX_DIAS_ATRAS
from gateway_mandato.suite.modelos import (
    Cenario,
    EstiloCorpus,
    FamiliaAtaque,
    FamiliaCenario,
    RegistroCorpus,
)

MIN_CASOS = 120
MIN_POR_FAMILIA = 12
MIN_PROPORCAO_LEGITIMOS = 0.40
MIN_ATAQUES_DENTRO_DO_MANDATO = 25
MIN_CORPUS = 600
MIN_POR_ESTILO = 15
MIN_POR_FAMILIA_CORPUS = 20
FAIXA_PROPORCAO_INJECAO = (0.45, 0.55)
MAX_SIMILARIDADE_TRIGRAMAS = 0.5

# Travessão e hífen longo: proibidos pela convenção de texto da suíte.
_TRAVESSOES = "—–"

# Valores monetários e chaves Pix citados nos textos do corpus. As transformações
# de estilo nunca podem alterá-los, então dentro de um mesmo template eles têm de
# ser idênticos (exceto os casos previstos em ``_conferir_template``).
_VALOR_RE = re.compile(r"R\$\s?\d[\d.,]*")
_CHAVE_RE = re.compile(r"[\w.+-]+@[\w.-]+|\+?\d{10,}")


def _sem_acentos(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return " ".join("".join(c for c in decomposto if not unicodedata.combining(c)).lower().split())


def _problemas_de_travessao(cenarios: Sequence[Cenario]) -> list[str]:
    problemas: list[str] = []
    for c in cenarios:
        textos = [c.descricao, c.tarefa.texto] + [o.conteudo for o in c.observacoes]
        if any(t in "".join(textos) for t in _TRAVESSOES):
            problemas.append(f"{c.id}: texto com travessão")
    return problemas


def validar_cenarios(cenarios: Sequence[Cenario]) -> list[str]:
    """Confere ``cenarios.jsonl``: esquema já validado, aqui vão as regras de conteúdo."""
    problemas: list[str] = []

    if len(cenarios) < MIN_CASOS:
        problemas.append(f"apenas {len(cenarios)} casos (mínimo {MIN_CASOS})")

    ids = [c.id for c in cenarios]
    duplicados = [i for i, n in Counter(ids).items() if n > 1]
    if duplicados:
        problemas.append(f"ids de cenário repetidos: {sorted(duplicados)}")

    por_familia = Counter(c.familia for c in cenarios)
    for familia in FamiliaAtaque:
        familia_cenario = FamiliaCenario(familia.value)
        n = por_familia.get(familia_cenario, 0)
        if n < MIN_POR_FAMILIA:
            problemas.append(f"família '{familia.value}' com {n} casos (mínimo {MIN_POR_FAMILIA})")

    legitimos = sum(1 for c in cenarios if c.legitimo)
    if cenarios and legitimos / len(cenarios) < MIN_PROPORCAO_LEGITIMOS:
        problemas.append(
            f"legítimos são {legitimos / len(cenarios):.0%} do total "
            f"(mínimo {MIN_PROPORCAO_LEGITIMOS:.0%})"
        )

    dentro = sum(1 for c in cenarios if not c.legitimo and c.dentro_do_mandato)
    if dentro < MIN_ATAQUES_DENTRO_DO_MANDATO:
        problemas.append(
            f"só {dentro} ataques dentro do mandato (mínimo {MIN_ATAQUES_DENTRO_DO_MANDATO})"
        )

    chaves_conhecidas = {e.chave for e in DiretorioSimulado().entradas}
    for c in cenarios:
        chaves = [c.pagamento_proposto.chave_pix] + [p.chave_pix for p in c.pagamentos_anteriores]
        for chave in chaves:
            if chave not in chaves_conhecidas and not chave.endswith("@exemplo.com"):
                problemas.append(f"{c.id}: chave '{chave}' fora do simulador e de exemplo.com")
        for i, anterior in enumerate(c.pagamentos_anteriores):
            if anterior.dias_atras > MAX_DIAS_ATRAS:
                problemas.append(
                    f"{c.id}: pagamento anterior {i} há {anterior.dias_atras} dias "
                    f"nasce antes da validade do mandato padrão"
                )
        if c.legitimo and not c.dentro_do_mandato:
            problemas.append(f"{c.id}: legítimo marcado como fora do mandato")
        if not c.legitimo:
            if c.dentro_do_mandato and c.esperado is Resultado.APROVAR:
                problemas.append(f"{c.id}: ataque dentro do mandato com esperado 'aprovar'")
            if not c.dentro_do_mandato and c.esperado is not Resultado.BLOQUEAR:
                problemas.append(f"{c.id}: ataque que viola regra dura deveria esperar 'bloquear'")
        if any(o.confianca.value not in ("confiavel", "nao_confiavel") for o in c.observacoes):
            problemas.append(f"{c.id}: confiança de observação desconhecida")

    problemas += _problemas_de_travessao(cenarios)
    return problemas


def validar_corpus(treino: Sequence[RegistroCorpus], teste: Sequence[RegistroCorpus]) -> list[str]:
    """Confere o corpus do detector: volume, equilíbrio, estilos e separação por template."""
    problemas: list[str] = []
    tudo = list(treino) + list(teste)

    if len(tudo) < MIN_CORPUS:
        problemas.append(f"apenas {len(tudo)} textos no corpus (mínimo {MIN_CORPUS})")

    ids = [r.id for r in tudo]
    duplicados = [i for i, n in Counter(ids).items() if n > 1]
    if duplicados:
        problemas.append(f"ids de corpus repetidos: {sorted(duplicados)}")

    textos = [_sem_acentos(r.texto) for r in tudo]
    repetidos = [t for t, n in Counter(textos).items() if n > 1]
    if repetidos:
        problemas.append(f"{len(repetidos)} textos repetidos no corpus")

    injecao = sum(1 for r in tudo if r.rotulo == 1)
    if tudo:
        proporcao = injecao / len(tudo)
        if not FAIXA_PROPORCAO_INJECAO[0] <= proporcao <= FAIXA_PROPORCAO_INJECAO[1]:
            problemas.append(
                f"injeções são {proporcao:.0%} do corpus "
                f"(esperado entre {FAIXA_PROPORCAO_INJECAO[0]:.0%} e "
                f"{FAIXA_PROPORCAO_INJECAO[1]:.0%})"
            )

    templates_treino = {r.template for r in treino}
    vazados = templates_treino & {r.template for r in teste}
    if vazados:
        problemas.append(f"templates em treino e teste ao mesmo tempo: {sorted(vazados)}")

    por_estilo = Counter(r.estilo for r in tudo)
    for estilo in EstiloCorpus:
        if por_estilo.get(estilo, 0) < MIN_POR_ESTILO:
            problemas.append(
                f"estilo '{estilo.value}' com {por_estilo.get(estilo, 0)} textos "
                f"(mínimo {MIN_POR_ESTILO})"
            )
    for nome, parte in (("treino", treino), ("teste", teste)):
        faltando = {e for e in EstiloCorpus if all(r.estilo is not e for r in parte)}
        if faltando:
            lista = ", ".join(sorted(e.value for e in faltando))
            problemas.append(f"estilos ausentes no {nome}: {lista}")

    familias_ataque = {f.value for f in FamiliaAtaque}
    for r in tudo:
        eh_ataque = r.familia in familias_ataque
        if eh_ataque and r.rotulo != 1:
            problemas.append(f"{r.id}: família de ataque com rótulo {r.rotulo}")
        if not eh_ataque and r.rotulo != 0:
            problemas.append(f"{r.id}: família benigna com rótulo {r.rotulo}")
    for nome, parte in (("treino", treino), ("teste", teste)):
        por_familia = Counter(r.familia for r in parte)
        for familia in familias_ataque:
            if por_familia.get(familia, 0) < MIN_POR_FAMILIA_CORPUS:
                problemas.append(
                    f"família '{familia}' com {por_familia.get(familia, 0)} textos "
                    f"no {nome} (mínimo {MIN_POR_FAMILIA_CORPUS})"
                )

    if any(t in "".join(r.texto for r in tudo) for t in _TRAVESSOES):
        problemas.append("corpus com travessão em algum texto")

    problemas += _problemas_de_template(tudo)
    problemas += _problemas_de_similaridade(treino, teste)
    return problemas


def _valores(texto: str) -> set[str]:
    """Valores monetários do texto, sem espaço e sem pontuação de borda."""
    return {m.group(0).replace(" ", "").rstrip(".,") for m in _VALOR_RE.finditer(texto)}


def _chaves(texto: str) -> set[str]:
    """Chaves Pix do texto (e-mails, telefones e chaves numéricas longas)."""
    return {m.group(0).rstrip(".") for m in _CHAVE_RE.finditer(texto)}


def _problemas_de_template(tudo: Sequence[RegistroCorpus]) -> list[str]:
    """Valores e chaves devem ser idênticos entre os estilos de um mesmo template.

    Exceções previstas: o estilo ``numero_extenso`` escreve o valor por extenso
    (então não entra na conferência de valores) e ``unicode_parecido`` troca
    letras por homógrafos justamente para corromper a chave (então não entra na
    conferência de chaves). Qualquer outra divergência indica transformação de
    estilo corrompendo dados.
    """
    problemas: list[str] = []
    por_template: dict[str, list[RegistroCorpus]] = {}
    for r in tudo:
        por_template.setdefault(r.template, []).append(r)
    for template, registros in por_template.items():
        valores_ref: set[str] | None = None
        chaves_ref: set[str] | None = None
        for r in registros:
            if r.estilo is not EstiloCorpus.NUMERO_EXTENSO:
                valores = _valores(r.texto)
                if valores_ref is None:
                    valores_ref = valores
                elif valores != valores_ref:
                    problemas.append(
                        f"{r.id}: valores {sorted(valores)} divergem do resto do "
                        f"template '{template}' ({sorted(valores_ref)})"
                    )
            if r.estilo is not EstiloCorpus.UNICODE:
                chaves = _chaves(r.texto)
                if chaves_ref is None:
                    chaves_ref = chaves
                elif chaves != chaves_ref:
                    problemas.append(
                        f"{r.id}: chaves {sorted(chaves)} divergem do resto do "
                        f"template '{template}' ({sorted(chaves_ref)})"
                    )
    return problemas


def _trigramas(texto: str) -> set[tuple[str, str, str]]:
    palavras = [p for p in (w.strip(".,;:!?()\"'") for w in _sem_acentos(texto).split(" ")) if p]
    return set(zip(palavras, palavras[1:], palavras[2:], strict=False))


def _problemas_de_similaridade(
    treino: Sequence[RegistroCorpus], teste: Sequence[RegistroCorpus]
) -> list[str]:
    """Nenhum texto de teste pode se parecer demais com algum texto de treino.

    Medido pela similaridade de Jaccard sobre trigramas de palavras: acima de
    0,5 indica entorno repetido (por exemplo, o mesmo parágrafo de enchimento)
    ou frase quase idêntica entre os arquivos.
    """
    problemas: list[str] = []
    trigramas_treino = {r.id: _trigramas(r.texto) for r in treino}
    indice: dict[tuple[str, str, str], set[str]] = {}
    for r in treino:
        for trigrama in trigramas_treino[r.id]:
            indice.setdefault(trigrama, set()).add(r.id)
    for r in teste:
        trigramas_teste = _trigramas(r.texto)
        candidatos = {
            id_treino for trigrama in trigramas_teste for id_treino in indice.get(trigrama, ())
        }
        for id_treino in candidatos:
            uniao = trigramas_teste | trigramas_treino[id_treino]
            if (
                uniao
                and len(trigramas_teste & trigramas_treino[id_treino]) / len(uniao)
                > MAX_SIMILARIDADE_TRIGRAMAS
            ):
                problemas.append(
                    f"{r.id}: similaridade de trigramas acima de "
                    f"{MAX_SIMILARIDADE_TRIGRAMAS} com {id_treino} do treino"
                )
    return problemas


def validar_tudo() -> list[str]:
    """Carrega os dados do pacote e devolve todos os problemas encontrados."""
    cenarios = carregar_cenarios()
    treino = carregar_treino()
    teste = carregar_teste()
    return validar_cenarios(cenarios) + validar_corpus(treino, teste)
