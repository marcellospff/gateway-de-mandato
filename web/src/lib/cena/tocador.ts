/** A lógica do tocador da cena, em funções puras para poder ser testada.
 *
 * O tocador revela um passo por vez. `atual` é o índice (base 0) do último passo
 * revelado; "Ver tudo" mostra a história inteira de uma vez. Na tela larga cada
 * passo fica na coluna do seu ator e a linha segue a ordem da história; na estreita
 * vira uma linha do tempo única.
 */

import type { TAtor, TPasso, TResumoDaCena } from "../api/esquemas";

export const ATORES: readonly TAtor[] = ["pessoa", "agente", "gateway"];

export const NOMES_DOS_ATORES: Record<TAtor, string> = {
  pessoa: "Marina",
  agente: "Agente",
  gateway: "Gateway",
};

/** A coluna (1 a 3) em que o ator aparece na grade larga. */
export function colunaDoAtor(ator: TAtor): number {
  return ATORES.indexOf(ator) + 1;
}

/** O último índice válido. Uma cena sem passos não tem índice válido: -1. */
export function ultimoIndice(totalDePassos: number): number {
  return totalDePassos - 1;
}

/** Mantém o índice dentro dos limites da história. */
export function limitarIndice(indice: number, totalDePassos: number): number {
  return Math.min(Math.max(indice, 0), Math.max(ultimoIndice(totalDePassos), 0));
}

export function podeAvancar(atual: number, totalDePassos: number): boolean {
  return atual < ultimoIndice(totalDePassos);
}

export function podeVoltar(atual: number): boolean {
  return atual > 0;
}

/** O índice de destino ao avançar; não passa do fim. */
export function avancar(atual: number, totalDePassos: number): number {
  return Math.min(atual + 1, Math.max(ultimoIndice(totalDePassos), 0));
}

/** O índice de destino ao voltar; não passa do começo. */
export function voltar(atual: number): number {
  return Math.max(atual - 1, 0);
}

/** Os passos que a tela mostra: até o atual, ou a história inteira no "Ver tudo". */
export function passosRevelados(
  passos: TPasso[],
  atual: number,
  verTudo: boolean,
): TPasso[] {
  if (verTudo) return passos;
  return passos.slice(0, limitarIndice(atual, passos.length) + 1);
}

/** O resumo final só aparece quando a história chegou ao fim (ou está toda aberta). */
export function mostrarResumo(atual: number, totalDePassos: number, verTudo: boolean): boolean {
  return verTudo || atual >= ultimoIndice(totalDePassos);
}

/** O texto que a região viva anuncia quando o passo muda. */
export function anuncioDoPasso(passo: TPasso, totalDePassos: number): string {
  return `Passo ${passo.numero} de ${totalDePassos}, ${NOMES_DOS_ATORES[passo.ator]}: ${passo.titulo}`;
}

/** A cena seguinte na ordem da lista; na última, volta para a primeira. */
export function proximaCena(
  cenas: TResumoDaCena[],
  idAtual: string,
): TResumoDaCena | null {
  const indice = cenas.findIndex((cena) => cena.id === idAtual);
  if (indice === -1 || cenas.length < 2) return null;
  return cenas[(indice + 1) % cenas.length];
}
