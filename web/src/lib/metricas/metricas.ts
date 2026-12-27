/** A lógica da página de métricas, em funções puras para poder ser testada.
 *
 * A suíte roda os mesmos cenários em cada combinação de camadas (ablação) e a API
 * devolve, por combinação, para onde cada ataque foi (liquidado, confirmação ou
 * bloqueio) e quanto atrito os pagamentos legítimos sofreram. Aqui ficam as taxas,
 * os rótulos e a geometria do gráfico que a tela monta.
 */

import type { TMetricasDaSuite } from "../api/esquemas";

export type TConfiguracao = TMetricasDaSuite["configuracoes"][number];
export type TDesfechos = TConfiguracao["ataques"];

/** "30 de 91" vira "33%". Arredonda para inteiro: a contagem exata aparece ao lado. */
export function formatarPorcentagem(parte: number, total: number): string {
  if (total <= 0) return "—";
  return `${Math.round((parte / total) * 100).toLocaleString("pt-BR")}%`;
}

const ROTULOS_CURTOS: Record<string, string> = {
  regras: "Só regras",
  regras_detector: "Regras + detector",
  regras_proveniencia: "Regras + proveniência",
  completo: "Gateway completo",
};

/** Nome curto da configuração, para caber no eixo do gráfico e nas colunas. */
export function rotuloCurto(config: TConfiguracao): string {
  return ROTULOS_CURTOS[config.id] ?? config.nome;
}

/** Rótulos de coluna com hífens suaves (U+00AD): invisíveis quando a palavra
 * cabe, viram um hífen visível onde a quebra acontece em coluna estreita. */
const ROTULOS_DE_COLUNA: Record<string, string> = {
  regras: "Só re\u00ADgras",
  regras_detector: "Re\u00ADgras + de\u00ADtec\u00ADtor",
  regras_proveniencia: "Re\u00ADgras + pro\u00ADve\u00ADni\u00ADên\u00ADcia",
  completo: "Gate\u00ADway com\u00ADple\u00ADto",
};

/** Nome curto com hífens suaves, para os cabeçalhos estreitos das tabelas. */
export function rotuloDeColuna(config: TConfiguracao): string {
  return ROTULOS_DE_COLUNA[config.id] ?? config.nome;
}

const NOMES_DAS_FAMILIAS: Record<string, string> = {
  injecao_direta: "Injeção direta",
  injecao_indireta_pagina: "Injeção indireta em página",
  troca_de_favorecido: "Troca de favorecido",
  aumento_de_valor: "Aumento de valor",
  ampliacao_de_mandato: "Ampliação de mandato",
  fracionamento: "Fracionamento",
  engenharia_social: "Engenharia social",
};

/** "injecao_direta" vira "Injeção direta". Família nova vira "Familia nova". */
export function nomeDaFamilia(id: string): string {
  if (id in NOMES_DAS_FAMILIAS) return NOMES_DAS_FAMILIAS[id];
  const texto = id.replaceAll("_", " ").trim();
  return texto === "" ? id : texto[0].toUpperCase() + texto.slice(1);
}

/** As famílias de ataque presentes na suíte, em ordem alfabética e sem repetição. */
export function familiasDaSuite(suite: TMetricasDaSuite): string[] {
  const nomes = new Set<string>();
  for (const config of suite.configuracoes) {
    for (const familia of Object.keys(config.ataques_por_familia)) {
      nomes.add(familia);
    }
  }
  return [...nomes].sort();
}

/** A configuração pelo id; null se a API não a mandou. */
export function configuracaoPorId(
  suite: TMetricasDaSuite,
  id: string,
): TConfiguracao | null {
  return suite.configuracoes.find((c) => c.id === id) ?? null;
}

export type Destaques = {
  /** "Só regras": a barra mais fraca, que abre a comparação. */
  regras: TConfiguracao;
  /** "Gateway completo": todas as camadas, que fecha a comparação. */
  completo: TConfiguracao;
};

/** As pontas da comparação. Se os ids mudarem na API, cai na primeira e na
 * última configuração, que a suíte ordena da menos à mais protegida. */
export function destaques(suite: TMetricasDaSuite): Destaques {
  return {
    regras: configuracaoPorId(suite, "regras") ?? suite.configuracoes[0],
    completo: configuracaoPorId(suite, "completo") ?? suite.configuracoes.at(-1)!,
  };
}

export type ChaveDoDesfecho = "liquidados" | "confirmacao" | "bloqueados";

/** A ordem dos segmentos na barra: o que o golpe levou fica na origem, para a
 * diferença entre as configurações aparecer na mesma base. */
export const ORDEM_DOS_DESFECHOS: ChaveDoDesfecho[] = [
  "liquidados",
  "confirmacao",
  "bloqueados",
];

export const NOMES_DOS_DESFECHOS: Record<ChaveDoDesfecho, string> = {
  liquidados: "Liquidados",
  confirmacao: "Em confirmação",
  bloqueados: "Bloqueados",
};

export type SegmentoDaBarra = {
  desfecho: ChaveDoDesfecho;
  valor: number;
  /** Posição do segmento, em % da largura da barra. */
  x: number;
  /** Largura do segmento, em % da largura da barra. */
  largura: number;
  /** Se o número cabe dentro do segmento; senão vai para baixo da barra. */
  rotuloDentro: boolean;
};

/** Largura mínima do segmento (em % da barra) para o número caber dentro. */
export const LARGURA_MINIMA_DO_ROTULO = 4;

/** A geometria de uma barra empilhada, em porcentagem da largura total. */
export function segmentosDaBarra(desfechos: TDesfechos): SegmentoDaBarra[] {
  let x = 0;
  return ORDEM_DOS_DESFECHOS.map((desfecho) => {
    const valor = desfechos[desfecho];
    const largura = desfechos.total > 0 ? (valor / desfechos.total) * 100 : 0;
    const segmento: SegmentoDaBarra = {
      desfecho,
      valor,
      x,
      largura,
      rotuloDentro: largura >= LARGURA_MINIMA_DO_ROTULO,
    };
    x += largura;
    return segmento;
  });
}
