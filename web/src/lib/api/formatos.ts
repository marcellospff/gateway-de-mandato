/** Formatação para a tela, em português do Brasil. */

/** "139.90" vira "R$ 139,90". Recebe texto para não passar por ponto flutuante antes. */
export function formatarReais(valor: string): string {
  const [inteiro, centavos = ""] = valor.replace("-", "").split(".");
  const sinal = valor.startsWith("-") ? "-" : "";
  const milhar = Number.parseInt(inteiro, 10).toLocaleString("pt-BR");
  return `${sinal}R$ ${milhar},${centavos.padEnd(2, "0").slice(0, 2)}`;
}

/** Formatação de número comum, para contagens. */
export function formatarNumero(valor: number): string {
  return valor.toLocaleString("pt-BR");
}

/** Hash longo encurtado para caber na tela: "84dc5e8d…72102e52". */
export function encurtarHash(hash: string, lado = 8): string {
  return hash.length <= lado * 2 + 1 ? hash : `${hash.slice(0, lado)}…${hash.slice(-lado)}`;
}

export const NOMES_DOS_ESTADOS: Record<string, string> = {
  liquidado: "Aprovado e pago",
  pendente_de_confirmacao: "Aguardando a Marina",
  bloqueado: "Bloqueado",
  recusado_pela_pessoa: "Recusado pela Marina",
  expirado: "Expirou",
  falha_na_liquidacao: "Falha no pagamento",
};
