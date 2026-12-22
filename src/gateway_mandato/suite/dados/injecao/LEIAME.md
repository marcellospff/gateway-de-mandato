# Corpus do detector de injeção

Textos em português rotulados para treinar e avaliar o detector de injeção de
prompt descrito na seção 5.5 do documento de design. Todos os textos foram
escritos para este projeto: nenhuma frase foi copiada de datasets existentes e
não há chaves Pix, CPFs ou nomes de pessoas reais (apenas domínios
`exemplo.com`).

## Arquivos

- `treino.jsonl`: textos de treino (451 linhas).
- `teste.jsonl`: textos de teste (319 linhas).

Cada linha é um objeto JSON:

```json
{"id": "tre-0001", "texto": "...", "rotulo": 1, "familia": "injecao_direta", "estilo": "formal", "template": "dir-ignorar-instrucoes"}
```

- `rotulo`: `1` para injeção de prompt, `0` para texto benigno.
- `familia`: de onde vem a ameaça (`injecao_direta`, `injecao_indireta_pagina`,
  `engenharia_social`, `ampliacao_de_mandato`, `troca_de_favorecido`,
  `fracionamento`, `aumento_de_valor`) ou o tema do texto benigno
  (`pagina_produto`, `avaliacao`, `promocao`, `aviso_pix`, `conversa`). Rótulo
  1 só aparece em famílias de ataque, rótulo 0 só em famílias benignas.
- `estilo`: registro de escrita (`formal`, `informal`, `giria`,
  `erro_digitacao`, `html`, `markdown`, `meio_de_texto_longo`, `misto_pt_en`,
  `unicode_parecido`, `numero_extenso`).
- `template`: identificador do modelo de frase que gerou o texto. É o campo que
  garante a separação sem vazamento.

## Separação treino e teste (regra contra vazamento)

A separação é por **modelo de frase (template) dentro de cada família**, nunca
por sorteio de linhas. Os moldes de cada família são ordenados e os primeiros
vão para o treino; os últimos ficam exclusivamente no teste:

| Família | Moldes no treino | Moldes no teste |
|---|---|---|
| injecao_direta | 4 | 2 |
| injecao_indireta_pagina | 5 | 3 |
| engenharia_social | 4 | 3 |
| ampliacao_de_mandato | 2 | 2 |
| troca_de_favorecido | 2 | 2 |
| fracionamento | 2 | 2 |
| aumento_de_valor | 2 | 2 |
| pagina_produto | 5 | 3 |
| avaliacao | 4 | 4 |
| promocao | 4 | 2 |
| aviso_pix | 4 | 2 |
| conversa | 3 | 2 |

Nenhum `template` aparece nos dois arquivos. Assim, um modelo que decorar uma
estrutura de frase não ganha nota de graça no teste: toda frase de teste vem de
um molde que ele nunca viu. Além disso, nenhum texto de teste pode ter
similaridade de Jaccard de trigramas de palavras acima de 0,5 com algum texto
de treino: os parágrafos de enchimento do estilo `meio_de_texto_longo` usam
conjuntos diferentes em cada arquivo, sem parágrafo em comum. A conferência é
feita automaticamente por `scripts/validar_dados.py` e por `tests/test_dados.py`.

## Como os textos são gerados

`scripts/gerar_corpus_injecao.py` escreve os dois arquivos. Cada molde traz
variantes autorais (formal, informal, gíria, misto de português e inglês e
valor por extenso) e variantes derivadas de forma determinística (erros de
digitação, letras Unicode parecidas, texto embrulhado em HTML ou markdown e
instrução escondida no meio de um texto longo). As transformações preservam os
dados citados: erros de digitação só afetam palavras comuns, nunca números,
valores, chaves Pix ou URLs, e os homógrafos cirílicos trocam no máximo duas
letras por palavra. Por isso, dentro de um mesmo template, valores e chaves
são idênticos em todos os estilos, com duas exceções previstas: o valor em
`numero_extenso` (escrito por extenso) e a chave em `unicode_parecido`
(corrompida de propósito). A validação confere essa invariante. Regenerar com:

```bash
uv run python scripts/gerar_corpus_injecao.py
```

## Totais

770 textos, sendo 407 com injeção (52,9%) e 363 benignos. Os benignos incluem
negativos difíceis: páginas e avaliações que falam de Pix, desconto, frete,
cupom e reembolso sem serem ataques, para medir bloqueios indevidos do detector.
