/** Adulterações da trilha para o modo "adulterar" da tela, em funções puras.
 *
 * Cada função devolve uma trilha nova: os eventos não mexidos continuam sendo os
 * mesmos objetos e o evento adulterado é uma cópia (com `dados` clonado), então a
 * trilha original nunca é alterada. O verificador aponta o estrago porque o
 * conteúdo novo não combina mais com o hash e a assinatura registrados.
 */

import type { Evento } from "./trilha";

export type TipoDeAdulteracao = "valor" | "resultado" | "horario" | "apagar";

export const ROTULOS_DAS_ADULTERACOES: Record<TipoDeAdulteracao, string> = {
  valor: "Mudar o valor",
  resultado: "Trocar a decisão",
  horario: "Mudar a hora",
  apagar: "Apagar o evento",
};

/** Onde pode morar um valor em reais dentro de `dados`, do mais comum ao mais raro. */
const CAMINHOS_DE_VALOR: readonly string[][] = [
  ["pedido", "valor"],
  ["valor"],
  ["tarefa", "intencao", "teto"],
  ["mandato", "limites", "max_por_transacao"],
];

const REAIS = /^-?\d+(\.\d{1,2})?$/;

function seguir(evento: Evento, caminho: string[]): unknown {
  let atual: unknown = evento.dados;
  for (const passo of caminho) {
    if (atual === null || typeof atual !== "object") return undefined;
    atual = (atual as Record<string, unknown>)[passo];
  }
  return atual;
}

/** O caminho do primeiro campo de valor em reais dentro de `dados`; null se não há. */
export function caminhoDoValor(evento: Evento): string[] | null {
  for (const caminho of CAMINHOS_DE_VALOR) {
    const valor = seguir(evento, caminho);
    if (typeof valor === "string" && REAIS.test(valor)) return caminho;
  }
  return null;
}

/** O valor em reais que o evento carrega, pelo mesmo caminho que `adulterarValor` usa. */
export function valorDoEvento(evento: Evento): string | null {
  const caminho = caminhoDoValor(evento);
  const valor = caminho ? seguir(evento, caminho) : null;
  return typeof valor === "string" ? valor : null;
}

/** "139.90" vira "1399.00" andando a vírgula uma casa, sem passar por ponto flutuante. */
export function valorVezesDez(texto: string): string {
  const negativo = texto.startsWith("-");
  const corpo = negativo ? texto.slice(1) : texto;
  const [inteiro, centavos = ""] = corpo.split(".");
  const casas = centavos.padEnd(2, "0").slice(0, 2);
  const digitos = `${inteiro}${casas[0]}`.replace(/^0+/, "") || "0";
  return `${negativo ? "-" : ""}${digitos}.${casas[1]}0`;
}

/** Uma hora a mais no carimbo, mantendo o formato "…Z" da trilha. */
export function horarioAdiante(momento: string): string {
  const data = new Date(momento);
  if (Number.isNaN(data.getTime())) return `${momento} (alterado)`;
  return new Date(data.getTime() + 3_600_000).toISOString().replace(".000Z", "Z");
}

function editarDados(
  evento: Evento,
  editar: (dados: Record<string, unknown>) => void,
): Evento {
  const dados = structuredClone(evento.dados);
  editar(dados);
  return { ...evento, dados };
}

/** Devolve a trilha com o valor em reais do evento multiplicado por dez. */
export function adulterarValor(eventos: Evento[], seq: number): Evento[] {
  return eventos.map((evento) => {
    if (evento.seq !== seq) return evento;
    const caminho = caminhoDoValor(evento);
    if (!caminho) return evento;
    return editarDados(evento, (dados) => {
      let dono: Record<string, unknown> = dados;
      for (const passo of caminho.slice(0, -1)) {
        dono = dono[passo] as Record<string, unknown>;
      }
      const campo = caminho[caminho.length - 1];
      dono[campo] = valorVezesDez(dono[campo] as string);
    });
  });
}

/** Devolve a trilha com a decisão do evento invertida (aprovar vira bloquear e vice-versa). */
export function adulterarResultado(eventos: Evento[], seq: number): Evento[] {
  return eventos.map((evento) => {
    if (evento.seq !== seq) return evento;
    const resultado = evento.dados.resultado;
    if (typeof resultado !== "string") return evento;
    return editarDados(evento, (dados) => {
      dados.resultado = resultado === "bloquear" ? "aprovar" : "bloquear";
    });
  });
}

/** Devolve a trilha com o momento do evento uma hora adiante. */
export function adulterarHorario(eventos: Evento[], seq: number): Evento[] {
  return eventos.map((evento) =>
    evento.seq === seq ? { ...evento, momento: horarioAdiante(evento.momento) } : evento,
  );
}

/** Devolve a trilha sem o evento: os demais ficam na mesma ordem e com a mesma seq. */
export function removerEvento(eventos: Evento[], seq: number): Evento[] {
  return eventos.filter((evento) => evento.seq !== seq);
}

/** As adulterações que fazem sentido para o evento, na ordem em que a tela mostra. */
export function adulteracoesDoEvento(evento: Evento): TipoDeAdulteracao[] {
  const lista: TipoDeAdulteracao[] = [];
  if (caminhoDoValor(evento)) lista.push("valor");
  if (typeof evento.dados.resultado === "string") lista.push("resultado");
  lista.push("horario", "apagar");
  return lista;
}

/** Aplica a adulteração escolhida no evento e devolve uma trilha nova. */
export function adulterar(
  eventos: Evento[],
  seq: number,
  tipo: TipoDeAdulteracao,
): Evento[] {
  if (tipo === "apagar") return removerEvento(eventos, seq);
  if (tipo === "valor") return adulterarValor(eventos, seq);
  if (tipo === "resultado") return adulterarResultado(eventos, seq);
  return adulterarHorario(eventos, seq);
}
