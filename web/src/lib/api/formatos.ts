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

/** Junta a contagem ao substantivo no número certo: "1 evento", "10 eventos". */
export function quantos(n: number, singular: string, plural: string): string {
  return `${formatarNumero(n)} ${n === 1 ? singular : plural}`;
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

export const NOMES_DAS_CATEGORIAS: Record<string, string> = {
  pet: "pet",
  mercado: "mercado",
  farmacia: "farmácia",
  restaurante: "restaurante",
  transporte: "transporte",
  eletronicos: "eletrônicos",
  vestuario: "vestuário",
  servicos: "serviços",
};

/** "2026-12-11T14:00:07Z" vira "14:00:07" (a demo conta a história em UTC). */
export function formatarHora(momento: string): string {
  const data = new Date(momento);
  if (Number.isNaN(data.getTime())) return momento;
  return data.toLocaleTimeString("pt-BR", { hour12: false, timeZone: "UTC" });
}

/** "2026-12-11T14:00:00Z" vira "11/12/2026". */
export function formatarData(momento: string): string {
  const data = new Date(momento);
  if (Number.isNaN(data.getTime())) return momento;
  return data.toLocaleDateString("pt-BR", { timeZone: "UTC" });
}
