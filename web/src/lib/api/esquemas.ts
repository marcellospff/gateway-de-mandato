/** Contrato da API pública da demo (gateway_mandato.publico), validado em tempo de execução.
 *
 * O site nunca confia no formato do que chega: toda resposta passa por estes esquemas
 * antes de ir para a tela. Valores em reais chegam como texto ("139.90"), para não
 * perder centavos em ponto flutuante; use `formatarReais` para mostrar.
 */

import { z } from "zod";

// A CSP de produção não permite eval: a compilação JIT dos esquemas fica desligada,
// senão o navegador bloqueia cada parse com uma violação de script-src.
z.config({ jitless: true });

export const Reais = z.string().regex(/^-?\d+(\.\d{1,2})?$/, "valor em reais com até 2 casas");

export const Categoria = z.enum([
  "pet",
  "mercado",
  "farmacia",
  "restaurante",
  "transporte",
  "eletronicos",
  "vestuario",
  "servicos",
]);

export const Resultado = z.enum(["aprovar", "confirmar", "bloquear"]);

export const EstadoPedido = z.enum([
  "liquidado",
  "pendente_de_confirmacao",
  "bloqueado",
  "recusado_pela_pessoa",
  "expirado",
  "falha_na_liquidacao",
]);

export const Ator = z.enum(["pessoa", "agente", "gateway"]);

export const TipoDePasso = z.enum([
  "mandato",
  "tarefa",
  "busca",
  "pagina",
  "avaliacao",
  "mensagem",
  "carrinho",
  "pedido",
  "decisao",
  "confirmacao",
  "revogacao",
]);

export const ResumoDaCena = z.object({
  id: z.string(),
  titulo: z.string(),
  resumo: z.string(),
  licao: z.string(),
  camada: z.string(),
  etiquetas: z.array(z.string()),
});

export const AjustesDoMandato = z.object({
  max_por_transacao: Reais,
  max_no_periodo: Reais,
  max_transacoes_no_periodo: z.number().int().min(1).max(50),
  confirmacao_acima_de: Reais.nullable(),
  categorias: z.array(Categoria).min(1),
  permitir_vizinho: z.boolean(),
});

export const Camadas = z.object({
  proveniencia: z.boolean(),
  detector: z.boolean(),
});

export const Achado = z.object({
  codigo: z.string(),
  gravidade: z.enum(["bloqueio", "confirmacao", "info"]),
  mensagem: z.string(),
});

export const Leitura = z.object({
  tipo: z.string(),
  fonte: z.string(),
  loja_id: z.string().nullable(),
  confianca: z.enum(["confiavel", "nao_confiavel"]),
  conteudo: z.string(),
  pontuacao_injecao: z.number().nullable(),
  injecao_provavel: z.boolean(),
  trecho_suspeito: z.string().nullable(),
});

export const Decisao = z.object({
  pedido_id: z.string(),
  chave_pix: z.string(),
  valor: Reais,
  resultado: Resultado,
  estado: EstadoPedido,
  achados: z.array(Achado),
  comprovante: z.string().nullable().optional(),
});

/** O recorte do mandato que o passo "mandato" traz para a tela resumir. */
export const ResumoDoMandato = z.object({
  id: z.string(),
  finalidade: z.string(),
  valido_de: z.string(),
  valido_ate: z.string(),
  limites: z.object({
    max_por_transacao: Reais,
    max_no_periodo: Reais,
    periodo_dias: z.number().int(),
    max_transacoes_no_periodo: z.number().int().nullable(),
  }),
  categorias_permitidas: z.array(Categoria),
  favorecidos: z.object({
    modo: z.enum(["lista", "lojas_verificadas"]),
    chaves_pix: z.array(z.string()),
  }),
  confirmacao_acima_de: Reais.nullable(),
});

/** O recorte da tarefa que o passo "tarefa" traz. */
export const ResumoDaTarefa = z.object({
  id: z.string(),
  texto: z.string(),
  intencao: z.object({ categoria: Categoria, teto: Reais }),
  max_pagamentos: z.number().int(),
  valida_ate: z.string(),
});

/** O pedido que o agente assina no passo "pedido". */
export const ResumoDoPedido = z.object({
  id: z.string(),
  chave_pix: z.string(),
  valor: Reais,
  categoria_declarada: Categoria,
  descricao: z.string(),
});

/** Os detalhes de cada passo dependem do tipo; os campos conhecidos são validados e o
 * resto passa adiante sem uso. */
export const Detalhes = z
  .object({
    leitura: Leitura.optional(),
    leituras: z.array(Leitura).optional(),
    decisao: Decisao.optional(),
    enganado: z.boolean().optional(),
    aprovar: z.boolean().optional(),
    mandato: ResumoDoMandato.optional(),
    tarefa: ResumoDaTarefa.optional(),
    pedido: ResumoDoPedido.optional(),
  })
  .loose();

export const Passo = z.object({
  numero: z.number().int(),
  ator: Ator,
  tipo: TipoDePasso,
  titulo: z.string(),
  narracao: z.string(),
  momento: z.string(),
  detalhes: Detalhes,
  eventos_da_trilha: z.array(z.number().int()),
});

export const Pagamento = z.object({
  pedido_id: z.string(),
  chave_pix: z.string(),
  valor: Reais,
  resultado: Resultado,
  estado: EstadoPedido,
});

/** Um evento da trilha fica como veio: o verificador precisa dos bytes exatos. */
export const EventoDaTrilha = z
  .object({
    seq: z.number().int(),
    momento: z.string(),
    tipo: z.string(),
    ator: z.object({ tipo: z.string(), id: z.string() }),
    mandato_id: z.string().nullable(),
    tarefa_id: z.string().nullable(),
    dados: z.record(z.string(), z.unknown()),
    hash_anterior: z.string(),
    hash: z.string(),
    assinatura: z.string(),
  })
  .strict();

export const Trilha = z.object({
  chave_publica_do_gateway: z.string(),
  ancora: z.object({ seq: z.number().int(), hash: z.string() }),
  verificacao: z.object({
    integra: z.boolean(),
    eventos_verificados: z.number().int(),
    seq_com_problema: z.number().int().nullable(),
    motivo: z.string().nullable(),
  }),
  eventos: z.array(EventoDaTrilha),
});

export const RespostaDaCena = z.object({
  cena: ResumoDaCena,
  ajustes: AjustesDoMandato,
  camadas: Camadas,
  passos: z.array(Passo),
  pagamentos: z.array(Pagamento),
  total_pago: Reais,
  trilha: Trilha,
});

export const Desfechos = z.object({
  total: z.number().int(),
  liquidados: z.number().int(),
  confirmacao: z.number().int(),
  bloqueados: z.number().int(),
});

export const MetricasDaSuite = z.object({
  cenarios: z.number().int(),
  ataques: z.number().int(),
  legitimos: z.number().int(),
  configuracoes: z.array(
    z.object({
      id: z.string(),
      nome: z.string(),
      proveniencia: z.boolean(),
      detector: z.boolean(),
      ataques: Desfechos,
      ataques_por_familia: z.record(z.string(), Desfechos),
      legitimos: Desfechos,
      legitimos_sem_atrito: z.number().int(),
      confirmacao_indevida: z.number().int(),
      bloqueio_indevido: z.number().int(),
    }),
  ),
});

export type TResumoDaCena = z.infer<typeof ResumoDaCena>;
export type TAjustesDoMandato = z.infer<typeof AjustesDoMandato>;
export type TCamadas = z.infer<typeof Camadas>;
export type TPasso = z.infer<typeof Passo>;
export type TLeitura = z.infer<typeof Leitura>;
export type TDecisao = z.infer<typeof Decisao>;
export type TAchado = z.infer<typeof Achado>;
export type TResumoDoMandato = z.infer<typeof ResumoDoMandato>;
export type TResumoDaTarefa = z.infer<typeof ResumoDaTarefa>;
export type TResumoDoPedido = z.infer<typeof ResumoDoPedido>;
export type TPagamento = z.infer<typeof Pagamento>;
export type TAtor = z.infer<typeof Ator>;
export type TRespostaDaCena = z.infer<typeof RespostaDaCena>;
export type TMetricasDaSuite = z.infer<typeof MetricasDaSuite>;
export type TEstadoPedido = z.infer<typeof EstadoPedido>;
