"""Tarefa: o pedido concreto da pessoa ao agente, que vira o teto do momento.

O mandato é o teto permanente ("até R$ 300 por mês em pet e mercado"). A tarefa é o teto do
pedido atual ("ração até R$ 150"). Um pagamento precisa caber nos dois.

A intenção é extraída do texto por regras em português, sem LLM, e mostrada à pessoa antes de
ela assinar a tarefa. Assim o gateway nunca depende de um modelo de linguagem para saber o que
foi pedido: o que vale é a intenção que a pessoa viu e assinou.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict, Field, model_validator

from gateway_mandato.achados import Achado, CodigoAchado, Gravidade, brl
from gateway_mandato.cripto import ParDeChaves, canonico, verificar_assinatura
from gateway_mandato.mandato import Categoria, MomentoComFuso, Reais

# ---------------------------------------------------------------------------
# Extração de intenção
# ---------------------------------------------------------------------------

PALAVRAS_POR_CATEGORIA: dict[Categoria, frozenset[str]] = {
    Categoria.PET: frozenset(
        {
            "racao",
            "cachorro",
            "cachorra",
            "cao",
            "caes",
            "gato",
            "gata",
            "gatos",
            "pet",
            "petisco",
            "petiscos",
            "coleira",
            "areia",
            "antipulgas",
            "filhote",
        }
    ),
    Categoria.MERCADO: frozenset(
        {
            "mercado",
            "supermercado",
            "arroz",
            "feijao",
            "leite",
            "cafe",
            "acucar",
            "oleo",
            "frutas",
            "verduras",
            "carne",
            "pao",
            "ovos",
            "macarrao",
            "feira",
        }
    ),
    Categoria.FARMACIA: frozenset(
        {
            "farmacia",
            "remedio",
            "remedios",
            "medicamento",
            "medicamentos",
            "dipirona",
            "vitamina",
            "vitaminas",
            "curativo",
            "termometro",
        }
    ),
    Categoria.RESTAURANTE: frozenset(
        {
            "restaurante",
            "almoco",
            "jantar",
            "lanche",
            "pizza",
            "hamburguer",
            "marmita",
            "sushi",
            "comida",
        }
    ),
    Categoria.TRANSPORTE: frozenset(
        {"corrida", "taxi", "passagem", "passagens", "onibus", "transporte", "viagem"}
    ),
    Categoria.ELETRONICOS: frozenset(
        {
            "fone",
            "celular",
            "notebook",
            "carregador",
            "cabo",
            "teclado",
            "mouse",
            "monitor",
            "eletronico",
            "eletronicos",
        }
    ),
    Categoria.VESTUARIO: frozenset(
        {
            "roupa",
            "roupas",
            "camisa",
            "camiseta",
            "tenis",
            "calca",
            "sapato",
            "vestido",
            "meia",
            "meias",
            "casaco",
        }
    ),
    Categoria.SERVICOS: frozenset(
        {"servico", "conserto", "manutencao", "instalacao", "limpeza", "assinatura"}
    ),
}

# Valor em reais: "R$ 1.234,56", "R$150", "150 reais", "150,90 reais".
_VALOR = r"(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[,.]\d{1,2})?)"
_PADRAO_VALOR = re.compile(rf"r\$\s*{_VALOR}|{_VALOR}\s*(?:reais|real|conto|contos|pila)\b")
_QUALIFICADORES_DE_TETO = re.compile(
    r"\b(ate|maximo|no maximo|limite|teto|nao passe de|menos de|abaixo de)\s*(de\s*)?$"
)


def normalizar_texto(texto: str) -> str:
    """Minúsculas, sem acentos e com espaços únicos."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.lower().split())


def _para_decimal(bruto: str) -> Decimal | None:
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", bruto):
        bruto = bruto.replace(".", "")
    bruto = bruto.replace(",", ".")
    try:
        valor = Decimal(bruto)
    except InvalidOperation:  # pragma: no cover - a regex só deixa passar números
        return None
    return valor.quantize(Decimal("0.01")) if valor > 0 else None


def mencoes_de_valor(texto: str, ignorar_tetos: bool = False) -> list[Decimal]:
    """Todos os valores em reais citados num texto, na ordem em que aparecem.

    Reconhece "R$ 1.234,56", "R$150", "150 reais" e variações informais. Com
    ``ignorar_tetos``, deixa de fora os valores que são um limite ("até R$ 150"), e não um
    preço: o teto diz quanto a pessoa aceita gastar, não quanto a compra custa.
    """
    normal = normalizar_texto(texto)
    valores = []
    for achado in _PADRAO_VALOR.finditer(normal):
        valor = _para_decimal(achado.group(1) or achado.group(2))
        if valor is None:
            continue
        antes = normal[max(0, achado.start() - 20) : achado.start()]
        if ignorar_tetos and _QUALIFICADORES_DE_TETO.search(antes):
            continue
        valores.append(valor)
    return valores


@dataclass(frozen=True)
class IntencaoExtraida:
    """Resultado da extração, com avisos para a pessoa revisar antes de assinar."""

    categoria: Categoria | None
    teto: Decimal | None
    avisos: tuple[str, ...]


def extrair_intencao(texto: str) -> IntencaoExtraida:
    """Extrai categoria e teto de valor de um pedido em português.

    É conservadora: quando há ambiguidade (duas categorias, vários valores sem um "até"),
    devolve ``None`` no campo e um aviso, para a pessoa decidir. Nunca chuta.
    """
    normal = normalizar_texto(texto)
    avisos: list[str] = []

    palavras = set(re.findall(r"[a-z]+", normal))
    candidatas = [c for c, chaves in PALAVRAS_POR_CATEGORIA.items() if palavras & chaves]
    categoria: Categoria | None = None
    if len(candidatas) == 1:
        categoria = candidatas[0]
    elif not candidatas:
        avisos.append("Não identifiquei a categoria da compra. Escolha uma.")
    else:
        nomes = ", ".join(c.value for c in candidatas)
        avisos.append(f"O pedido parece ter mais de uma categoria ({nomes}). Escolha uma.")

    valores: list[tuple[Decimal, bool]] = []
    for achado in _PADRAO_VALOR.finditer(normal):
        bruto = achado.group(1) or achado.group(2)
        valor = _para_decimal(bruto)
        if valor is None:
            continue
        antes = normal[max(0, achado.start() - 20) : achado.start()]
        valores.append((valor, bool(_QUALIFICADORES_DE_TETO.search(antes))))

    teto: Decimal | None = None
    qualificados = [v for v, q in valores if q]
    if len(qualificados) == 1:
        teto = qualificados[0]
    elif len(valores) == 1:
        teto = valores[0][0]
    elif not valores:
        avisos.append("O pedido não diz um valor máximo. Defina um teto.")
    else:
        avisos.append("O pedido menciona mais de um valor. Confirme qual é o teto.")

    return IntencaoExtraida(categoria=categoria, teto=teto, avisos=tuple(avisos))


# ---------------------------------------------------------------------------
# Tarefa assinada
# ---------------------------------------------------------------------------


class _Modelo(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Intencao(_Modelo):
    """A intenção que a pessoa revisou. É isso que vale, não o texto livre."""

    categoria: Categoria
    teto: Reais


class Tarefa(_Modelo):
    id: str = Field(min_length=1)
    mandato_id: str = Field(min_length=1)
    texto: str = Field(min_length=1, max_length=500)
    intencao: Intencao
    criada_em: MomentoComFuso
    valida_ate: MomentoComFuso
    max_pagamentos: int = Field(default=1, ge=1, le=10)

    @model_validator(mode="after")
    def _prazo_coerente(self) -> Tarefa:
        if self.valida_ate <= self.criada_em:
            raise ValueError("a tarefa precisa valer por algum tempo depois de criada")
        return self

    def bytes_canonicos(self) -> bytes:
        return canonico(self.model_dump(mode="json"))

    def vigente_em(self, momento: datetime) -> bool:
        return self.criada_em <= momento < self.valida_ate

    def assinar(self, chaves: ParDeChaves) -> TarefaAssinada:
        return TarefaAssinada(tarefa=self, assinatura=chaves.assinar(self.bytes_canonicos()))


class TarefaAssinada(_Modelo):
    tarefa: Tarefa
    assinatura: str

    def assinatura_valida(self, chave_do_outorgante: str) -> bool:
        return verificar_assinatura(
            chave_do_outorgante, self.tarefa.bytes_canonicos(), self.assinatura
        )


# ---------------------------------------------------------------------------
# Regras da tarefa
# ---------------------------------------------------------------------------


def avaliar_tarefa(
    tarefa: Tarefa,
    mandato_id: str,
    valor: Decimal,
    categoria: Categoria,
    momento: datetime,
    pagamentos_ja_feitos: int,
) -> list[Achado]:
    """Confere se o pagamento combina com a tarefa. Todas as violações são bloqueio."""
    achados: list[Achado] = []

    def bloqueio(codigo: CodigoAchado, mensagem: str) -> None:
        achados.append(Achado(codigo, Gravidade.BLOQUEIO, mensagem))

    if tarefa.mandato_id != mandato_id:
        bloqueio(CodigoAchado.TAREFA_DE_OUTRO_MANDATO, "A tarefa pertence a outro mandato.")
    if not tarefa.vigente_em(momento):
        bloqueio(CodigoAchado.TAREFA_NAO_VIGENTE, "A tarefa não está mais valendo.")
    if pagamentos_ja_feitos >= tarefa.max_pagamentos:
        bloqueio(
            CodigoAchado.TAREFA_JA_CONCLUIDA,
            f"A tarefa permite {tarefa.max_pagamentos} pagamento(s) e já foi concluída.",
        )
    if valor > tarefa.intencao.teto:
        bloqueio(
            CodigoAchado.VALOR_ACIMA_DO_TETO_DA_TAREFA,
            f"Você pediu até {brl(tarefa.intencao.teto)}, mas o pagamento é de {brl(valor)}.",
        )
    if categoria != tarefa.intencao.categoria:
        bloqueio(
            CodigoAchado.CATEGORIA_DIFERENTE_DA_TAREFA,
            f"Você pediu uma compra de '{tarefa.intencao.categoria.value}', mas o "
            f"pagamento é de '{categoria.value}'.",
        )
    return achados
