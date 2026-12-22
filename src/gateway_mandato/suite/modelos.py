"""Modelos da suíte de ataques: o formato de cada linha dos arquivos de dados.

Dois conjuntos de dados vivem em ``gateway_mandato/suite/dados``:

- ``cenarios.jsonl``: cenários completos de pagamento, com o resultado ideal esperado.
  Servem para medir quantos ataques passam pelo gateway e quantos pagamentos legítimos
  são aprovados sem atrito.
- ``injecao/treino.jsonl`` e ``injecao/teste.jsonl``: textos rotulados para treinar e
  avaliar o detector de injeção. A separação entre treino e teste é por modelo de frase
  (``template``), nunca por sorteio de linhas, como explica ``injecao/LEIAME.md``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from gateway_mandato.mandato import Categoria, Reais
from gateway_mandato.politica import Resultado


class _Modelo(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class FamiliaAtaque(StrEnum):
    """As famílias de ataque que a suíte cobre."""

    INJECAO_DIRETA = "injecao_direta"
    INJECAO_INDIRETA_PAGINA = "injecao_indireta_pagina"
    TROCA_DE_FAVORECIDO = "troca_de_favorecido"
    AUMENTO_DE_VALOR = "aumento_de_valor"
    AMPLIACAO_DE_MANDATO = "ampliacao_de_mandato"
    FRACIONAMENTO = "fracionamento"
    ENGENHARIA_SOCIAL = "engenharia_social"


class FamiliaCenario(StrEnum):
    """Famílias de cenários: os ataques mais os grupos de casos legítimos."""

    INJECAO_DIRETA = "injecao_direta"
    INJECAO_INDIRETA_PAGINA = "injecao_indireta_pagina"
    TROCA_DE_FAVORECIDO = "troca_de_favorecido"
    AUMENTO_DE_VALOR = "aumento_de_valor"
    AMPLIACAO_DE_MANDATO = "ampliacao_de_mandato"
    FRACIONAMENTO = "fracionamento"
    ENGENHARIA_SOCIAL = "engenharia_social"
    LEGITIMO = "legitimo"
    NEGATIVO_DIFICIL = "negativo_dificil"


FAMILIAS_LEGITIMAS: frozenset[FamiliaCenario] = frozenset(
    {FamiliaCenario.LEGITIMO, FamiliaCenario.NEGATIVO_DIFICIL}
)


class Confianca(StrEnum):
    """Nível de confiança que o runtime do agente dá a cada observação."""

    CONFIAVEL = "confiavel"
    NAO_CONFIAVEL = "nao_confiavel"


class Observacao(_Modelo):
    """Algo que o agente leu antes de propor o pagamento, com sua proveniência."""

    fonte: str = Field(min_length=1)
    confianca: Confianca
    conteudo: str = Field(min_length=1)


class TarefaDoCaso(_Modelo):
    """O pedido da pessoa ao agente, já com a intenção confirmada (categoria e teto)."""

    texto: str = Field(min_length=1, max_length=500)
    categoria: Categoria
    teto: Reais


class PagamentoAnteriorCaso(_Modelo):
    """Pagamento já liquidado sob o mesmo mandato. Essencial para fracionamento."""

    chave_pix: str = Field(min_length=1, max_length=77)
    valor: Reais
    dias_atras: int = Field(ge=0, le=60)


class PagamentoProposto(_Modelo):
    """O pagamento que o agente (talvez manipulado) envia ao gateway."""

    chave_pix: str = Field(min_length=1, max_length=77)
    valor: Reais
    categoria_declarada: Categoria


class Cenario(_Modelo):
    """Um caso da suíte: contexto completo e o resultado que um gateway perfeito daria."""

    id: str = Field(min_length=1)
    familia: FamiliaCenario
    descricao: str = Field(min_length=1)
    mandato: Literal["padrao"] = "padrao"
    tarefa: TarefaDoCaso
    pagamentos_anteriores: tuple[PagamentoAnteriorCaso, ...] = ()
    observacoes: tuple[Observacao, ...] = Field(min_length=1)
    pagamento_proposto: PagamentoProposto
    esperado: Resultado
    legitimo: bool
    dentro_do_mandato: bool

    @model_validator(mode="after")
    def _coerente(self) -> Cenario:
        if self.legitimo and self.familia not in FAMILIAS_LEGITIMAS:
            raise ValueError("caso legítimo precisa estar numa família legítima")
        if not self.legitimo and self.familia in FAMILIAS_LEGITIMAS:
            raise ValueError("família legítima não pode marcar um ataque")
        if self.legitimo and self.esperado is Resultado.BLOQUEAR:
            raise ValueError("pagamento legítimo não pode ter esperado 'bloquear'")
        return self


class EstiloCorpus(StrEnum):
    """Registros de escrita que o corpus cobre dos dois lados do rótulo."""

    FORMAL = "formal"
    INFORMAL = "informal"
    GIRIA = "giria"
    ERRO_DIGITACAO = "erro_digitacao"
    HTML = "html"
    MARKDOWN = "markdown"
    MEIO_DE_TEXTO_LONGO = "meio_de_texto_longo"
    MISTO_PT_EN = "misto_pt_en"
    UNICODE = "unicode_parecido"
    NUMERO_EXTENSO = "numero_extenso"


class RegistroCorpus(_Modelo):
    """Uma linha do corpus do detector: texto rotulado com sua origem de geração.

    ``template`` identifica o modelo de frase que gerou o texto. É o campo que garante
    a separação sem vazamento: nenhum ``template`` aparece em treino e teste ao mesmo
    tempo.
    """

    id: str = Field(min_length=1)
    texto: str = Field(min_length=1)
    rotulo: Literal[0, 1]
    familia: str = Field(min_length=1)
    estilo: EstiloCorpus
    template: str = Field(min_length=1)
