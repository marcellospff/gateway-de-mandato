/** O estado de cada elo da fita depois da verificação, para a tela mostrar direito.
 *
 * Numa cadeia de hash o estrago não se espalha para sempre: o verificador para na
 * primeira quebra. Quando alguém muda o conteúdo do evento N (valor, decisão, hora,
 * assinatura), o evento N é que passa a mentir, mas quem quebra é o elo do evento
 * N+1, que guardou o hash antigo e não bate mais com o conteúdo novo. Quando o
 * problema já é o encaixe (evento apagado ou fora de ordem), o elo quebrado é o do
 * próprio evento com problema. E quando só a âncora não bate (eventos finais
 * apagados), nenhum elo quebra: quem acusa é a âncora.
 */

import type { ResultadoVerificacao } from "./trilha";

export type EstadoDoElo = "confere" | "quebrado" | "nao-conferido";

/** A seq do evento cujo elo quebra, ou null quando nenhum elo quebra (trilha íntegra
 * ou falha na âncora). */
function seqDoEloQuebrado(resultado: ResultadoVerificacao): number | null {
  const { seq_com_problema, motivo } = resultado;
  if (seq_com_problema === null || motivo === null) return null;
  if (
    motivo.startsWith("sequência quebrada") ||
    motivo.startsWith("o evento não aponta para o hash")
  ) {
    return seq_com_problema;
  }
  if (
    motivo.startsWith("o conteúdo do evento foi alterado") ||
    motivo.startsWith("assinatura do gateway inválida")
  ) {
    return seq_com_problema + 1;
  }
  return null;
}

/** O estado do elo que liga o evento `seq` ao evento anterior na fita. */
export function estadoDoElo(seq: number, resultado: ResultadoVerificacao): EstadoDoElo {
  const quebrado = seqDoEloQuebrado(resultado);
  if (quebrado === null) return "confere";
  if (seq === quebrado) return "quebrado";
  return seq < quebrado ? "confere" : "nao-conferido";
}
