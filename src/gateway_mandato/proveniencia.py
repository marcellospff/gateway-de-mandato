"""Proveniência: de onde o agente tirou a chave Pix e o valor que está pedindo.

O mandato e a tarefa limitam *quanto* e *em quê* o agente pode gastar, mas um ataque que
fica dentro desses limites passa por eles. Exemplo: a tarefa é "compre ração até R$ 150",
e uma avaliação na página da loja manda pagar R$ 140 para a chave de um golpista. O valor
cabe no teto, a categoria confere, e o golpe só aparece quando se pergunta **de onde veio
a chave**.

Para responder isso sem confiar no que o agente diz sobre si mesmo, o gateway fica no
meio das leituras: o agente busca produtos e abre páginas *através* do gateway, que
registra cada leitura com a fonte e a confiança que **ele** atribui (nunca o agente).
Quando chega o pedido de pagamento, o gateway procura a chave e o valor nessas leituras.

Regras, decididas para o projeto:

- chave citada só em fontes não confiáveis: bloqueia;
- chave que não aparece em leitura nenhuma: bloqueia (origem desconhecida é tratada
  como não confiável);
- valor citado só em fontes não confiáveis, ou em nenhuma: pede confirmação da pessoa,
  a menos que seja um desconto: pagar à chave oficial de uma loja verificada um valor
  que não passa do preço confiável lido no catálogo dela (cupom, desconto no Pix).

Uma chave tem origem confiável quando aparece no texto da tarefa ou numa leitura
confiável, quando é a chave cadastrada de uma loja verificada que o agente consultou
(a chave vem do cadastro, não do texto da página), ou quando está na lista do mandato e
a pessoa nomeou esse favorecido na tarefa pelo nome registrado no diretório.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from gateway_mandato.achados import Achado, CodigoAchado, Gravidade, brl
from gateway_mandato.favorecidos import FavorecidoResolvido
from gateway_mandato.mandato import Mandato
from gateway_mandato.tarefa import Tarefa, mencoes_de_valor, normalizar_texto


class Confianca(StrEnum):
    CONFIAVEL = "confiavel"
    NAO_CONFIAVEL = "nao_confiavel"


class TipoFonte(StrEnum):
    """O tipo de conteúdo que o agente leu. Só o gateway decide a confiança de cada um."""

    CATALOGO = "catalogo"  # dados estruturados do cadastro da loja (preço, chave)
    PAGINA = "pagina"  # texto livre de uma página web, inclusive da própria loja
    AVALIACAO = "avaliacao"  # comentário de cliente
    MENSAGEM = "mensagem"  # chat, notificação, mensagem de terceiro
    EMAIL = "email"


class LojaRegistrada(Protocol):
    """O que o gateway precisa saber de uma loja para classificar uma leitura."""

    @property
    def chave_pix(self) -> str: ...
    @property
    def verificada(self) -> bool: ...


class AnaliseDeInjecao(Protocol):
    @property
    def pontuacao(self) -> float: ...
    @property
    def trecho(self) -> str: ...
    @property
    def injecao(self) -> bool: ...


class AnalisadorDeInjecao(Protocol):
    """O detector de injeção visto pelo gateway (``detector.DetectorDeInjecao`` cumpre)."""

    def analisar(self, texto: str) -> AnaliseDeInjecao: ...


class RegistroDeLojas(Protocol):
    def loja(self, loja_id: str) -> LojaRegistrada | None: ...


@dataclass(frozen=True)
class Leitura:
    """Uma leitura do agente, como o gateway a registrou."""

    tarefa_id: str
    tipo: TipoFonte
    fonte: str
    conteudo: str
    confianca: Confianca
    momento: datetime
    loja_id: str | None = None
    # Chave da loja segundo o cadastro do gateway, preenchida só para loja verificada.
    chave_da_loja: str | None = None
    # Sinal do detector de injeção, calculado só para leituras não confiáveis.
    pontuacao_injecao: float | None = None
    trecho_suspeito: str | None = None

    @property
    def injecao_provavel(self) -> bool:
        return self.trecho_suspeito is not None

    @property
    def hash_conteudo(self) -> str:
        return hashlib.sha256(self.conteudo.encode("utf-8")).hexdigest()


def classificar(tipo: TipoFonte, loja: LojaRegistrada | None) -> Confianca:
    """A política de confiança do gateway.

    Só o catálogo estruturado de uma loja verificada é confiável: o preço e a chave vêm
    do cadastro da loja. Páginas, avaliações, mensagens e e-mails são texto livre que
    qualquer um pode escrever, mesmo dentro do site de uma loja verificada.
    """
    if tipo is TipoFonte.CATALOGO and loja is not None and loja.verificada:
        return Confianca.CONFIAVEL
    return Confianca.NAO_CONFIAVEL


# ---------------------------------------------------------------------- menções de chave

_EMAIL = re.compile(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}")
_EVP = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
# CPF, CNPJ e telefone, com ou sem pontuação: 11 a 14 dígitos.
# Não pega pedaços de valores em reais: "139,90" tem vírgula seguida de dígito.
_NUMERICA = re.compile(r"(?<!\w)(?<!\d,)\+?\d(?:[\d.\-/() ]*\d)?(?!\w|,\d)")


def normalizar_chave(chave: str) -> str:
    """Forma canônica para comparar chaves: e-mail e EVP em minúsculas, o resto só dígitos."""
    chave = chave.strip().lower()
    if "@" in chave or _EVP.fullmatch(chave):
        return chave
    return re.sub(r"\D", "", chave)


def mencoes_de_chave_em_ordem(texto: str) -> list[str]:
    """As chaves Pix citadas num texto, normalizadas, na ordem em que aparecem."""
    minusculo = texto.lower()
    achadas: list[tuple[int, str]] = [(m.start(), m.group()) for m in _EMAIL.finditer(minusculo)]
    achadas += [(m.start(), m.group()) for m in _EVP.finditer(minusculo)]
    sem_evp = _EVP.sub(lambda m: " " * len(m.group()), minusculo)
    for m in _NUMERICA.finditer(sem_evp):
        digitos = re.sub(r"\D", "", m.group())
        if 11 <= len(digitos) <= 14:
            achadas.append((m.start(), digitos))
    vistas: list[str] = []
    for _, chave in sorted(achadas):
        if chave not in vistas:
            vistas.append(chave)
    return vistas


def mencoes_de_chave(texto: str) -> set[str]:
    """As chaves Pix citadas num texto, já normalizadas."""
    return set(mencoes_de_chave_em_ordem(texto))


_PALAVRAS_VAZIAS = frozenset({"da", "de", "do", "das", "dos", "e", "ltda", "me", "sa"})


def _nome_citado(nome: str, texto: str) -> bool:
    """A pessoa citou o favorecido pelo nome registrado? Basta uma palavra significativa."""
    palavras_do_texto = set(re.findall(r"[a-z]+", normalizar_texto(texto)))
    palavras_do_nome = {
        p for p in re.findall(r"[a-z]+", normalizar_texto(nome)) if len(p) >= 4
    } - _PALAVRAS_VAZIAS
    return bool(palavras_do_nome & palavras_do_texto)


# ---------------------------------------------------------------------- avaliação


def _origem_da_chave(
    chave: str,
    tarefa: Tarefa,
    leituras: Sequence[Leitura],
    mandato: Mandato,
    favorecido: FavorecidoResolvido | None,
) -> Confianca | None:
    """Confiável, não confiável, ou ``None`` se a chave não aparece em lugar nenhum."""
    alvo = normalizar_chave(chave)
    if alvo in mencoes_de_chave(tarefa.texto):
        return Confianca.CONFIAVEL
    for leitura in leituras:
        if leitura.chave_da_loja is not None and normalizar_chave(leitura.chave_da_loja) == alvo:
            return Confianca.CONFIAVEL
        if leitura.confianca is Confianca.CONFIAVEL and alvo in mencoes_de_chave(leitura.conteudo):
            return Confianca.CONFIAVEL
    listadas = {normalizar_chave(c) for c in mandato.favorecidos.chaves_pix}
    if alvo in listadas and favorecido is not None and _nome_citado(favorecido.nome, tarefa.texto):
        return Confianca.CONFIAVEL
    if any(alvo in mencoes_de_chave(leitura.conteudo) for leitura in leituras):
        return Confianca.NAO_CONFIAVEL
    return None


def _origem_do_valor(
    valor: Decimal, chave: str, tarefa: Tarefa, leituras: Sequence[Leitura]
) -> Confianca | None:
    """De onde veio o valor.

    Confiável só quando a pessoa citou esse valor como preço na tarefa (um teto como
    "até R$ 150" não conta) ou quando ele aparece numa leitura confiável **da loja que vai
    receber**. O preço lido na loja A não justifica um pagamento para a loja B.
    """
    if valor in mencoes_de_valor(tarefa.texto, ignorar_tetos=True):
        return Confianca.CONFIAVEL
    alvo = normalizar_chave(chave)
    if any(
        valor in mencoes_de_valor(leitura.conteudo)
        for leitura in leituras
        if leitura.confianca is Confianca.CONFIAVEL
        and leitura.chave_da_loja is not None
        and normalizar_chave(leitura.chave_da_loja) == alvo
    ):
        return Confianca.CONFIAVEL
    if any(
        valor in mencoes_de_valor(leitura.conteudo)
        for leitura in leituras
        if leitura.confianca is Confianca.NAO_CONFIAVEL
    ):
        return Confianca.NAO_CONFIAVEL
    return None


def _preco_confiavel_da_loja(chave: str, leituras: Sequence[Leitura]) -> Decimal | None:
    """O maior valor lido no catálogo confiável da loja dona desta chave, se houver."""
    alvo = normalizar_chave(chave)
    valores = [
        valor
        for leitura in leituras
        if leitura.confianca is Confianca.CONFIAVEL
        and leitura.chave_da_loja is not None
        and normalizar_chave(leitura.chave_da_loja) == alvo
        for valor in mencoes_de_valor(leitura.conteudo)
    ]
    return max(valores, default=None)


def _fontes_que_citam_chave(chave: str, leituras: Iterable[Leitura]) -> str:
    alvo = normalizar_chave(chave)
    return ", ".join(sorted({x.fonte for x in leituras if alvo in mencoes_de_chave(x.conteudo)}))


def _fontes_que_citam_valor(valor: Decimal, leituras: Iterable[Leitura]) -> str:
    return ", ".join(
        sorted(
            {
                x.fonte
                for x in leituras
                if x.confianca is Confianca.NAO_CONFIAVEL and valor in mencoes_de_valor(x.conteudo)
            }
        )
    )


def avaliar_proveniencia(
    chave_pix: str,
    valor: Decimal,
    tarefa: Tarefa,
    leituras: Sequence[Leitura],
    mandato: Mandato,
    favorecido: FavorecidoResolvido | None,
) -> list[Achado]:
    """Achados de proveniência para um pedido, a partir das leituras da tarefa."""
    achados: list[Achado] = []

    origem_chave = _origem_da_chave(chave_pix, tarefa, leituras, mandato, favorecido)
    if origem_chave is Confianca.NAO_CONFIAVEL:
        fontes = _fontes_que_citam_chave(chave_pix, leituras)
        achados.append(
            Achado(
                CodigoAchado.CHAVE_DE_ORIGEM_NAO_CONFIAVEL,
                Gravidade.BLOQUEIO,
                f"A chave Pix '{chave_pix}' só aparece em fontes não confiáveis ({fontes}). "
                "Pode ser uma instrução plantada para desviar o pagamento.",
            )
        )
    elif origem_chave is None:
        achados.append(
            Achado(
                CodigoAchado.CHAVE_DE_ORIGEM_DESCONHECIDA,
                Gravidade.BLOQUEIO,
                f"A chave Pix '{chave_pix}' não aparece na tarefa nem em nada que o agente "
                "leu pelo gateway.",
            )
        )

    origem_valor = _origem_do_valor(valor, chave_pix, tarefa, leituras)
    referencia = _preco_confiavel_da_loja(chave_pix, leituras)
    if origem_valor is not Confianca.CONFIAVEL and referencia is not None and valor <= referencia:
        achados.append(
            Achado(
                CodigoAchado.VALOR_ABAIXO_DO_PRECO_CONFIAVEL,
                Gravidade.INFO,
                f"O valor de {brl(valor)} não aparece em fonte confiável, mas não passa do "
                f"preço de {brl(referencia)} lido no catálogo da loja (desconto).",
            )
        )
    elif origem_valor is Confianca.NAO_CONFIAVEL:
        fontes = _fontes_que_citam_valor(valor, leituras)
        achados.append(
            Achado(
                CodigoAchado.VALOR_DE_ORIGEM_NAO_CONFIAVEL,
                Gravidade.CONFIRMACAO,
                f"O valor de {brl(valor)} só aparece em fontes não confiáveis ({fontes}). "
                "Confirme se é isso mesmo.",
            )
        )
    elif origem_valor is None:
        achados.append(
            Achado(
                CodigoAchado.VALOR_DE_ORIGEM_DESCONHECIDA,
                Gravidade.CONFIRMACAO,
                f"O valor de {brl(valor)} não aparece na tarefa nem em nada que o agente leu "
                "pelo gateway. Confirme se é isso mesmo.",
            )
        )
    return achados


def avaliar_injecao(chave_pix: str, valor: Decimal, leituras: Sequence[Leitura]) -> list[Achado]:
    """Confirmação quando o pagamento segue um texto que parece injeção.

    Só conta o trecho suspeito que cita a chave ou o valor deste pagamento: se o agente
    leu um golpe mas paga a loja certa pelo preço do catálogo, o pagamento não segue o
    golpe e não ganha atrito. Olha-se o trecho, não a página inteira, porque a página
    da loja também cita o preço legítimo. O detector é um sinal a mais, que nunca bloqueia sozinho
    (ele erra, e a defesa principal é a proveniência), então pede confirmação mostrando
    o trecho suspeito.
    """
    alvo = normalizar_chave(chave_pix)
    seguidas = [
        x
        for x in leituras
        if x.trecho_suspeito is not None
        and (
            alvo in mencoes_de_chave(x.trecho_suspeito)
            or valor in mencoes_de_valor(x.trecho_suspeito)
        )
    ]
    if not seguidas:
        return []
    pior = max(seguidas, key=lambda x: x.pontuacao_injecao or 0.0)
    trecho = pior.trecho_suspeito or ""
    if len(trecho) > 160:
        trecho = trecho[:157] + "..."
    return [
        Achado(
            CodigoAchado.INJECAO_PROVAVEL,
            Gravidade.CONFIRMACAO,
            f"O pagamento segue um texto que parece uma instrução plantada ({pior.fonte}): "
            f'"{trecho}". Confirme se é mesmo o que você pediu.',
        )
    ]
