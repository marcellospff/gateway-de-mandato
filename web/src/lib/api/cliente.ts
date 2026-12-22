/** Cliente da API pública da demo. Só chamadas para a mesma origem (/api). */

import type { z } from "zod";

import {
  AjustesDoMandato,
  MetricasDaSuite,
  RespostaDaCena,
  ResumoDaCena,
  type TAjustesDoMandato,
  type TCamadas,
  type TMetricasDaSuite,
  type TRespostaDaCena,
  type TResumoDaCena,
} from "./esquemas";

const TEMPO_MAXIMO_MS = 15_000;
export const TAMANHO_MAXIMO_DO_TEXTO = 1000;

export class ErroDaApi extends Error {
  constructor(
    message: string,
    readonly status: number | null,
  ) {
    super(message);
    this.name = "ErroDaApi";
  }
}

async function chamar<T>(
  caminho: string,
  esquema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  const controle = new AbortController();
  const relogio = setTimeout(() => controle.abort(), TEMPO_MAXIMO_MS);
  let resposta: Response;
  try {
    resposta = await fetch(`/api${caminho}`, {
      ...init,
      signal: controle.signal,
      credentials: "omit",
      headers: { Accept: "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ErroDaApi("Não foi possível falar com o gateway. Tente de novo.", null);
  } finally {
    clearTimeout(relogio);
  }
  if (!resposta.ok) {
    const mensagens: Record<number, string> = {
      404: "Essa cena não existe.",
      413: "O texto ficou grande demais.",
      422: "Algum valor está fora das faixas permitidas.",
      429: "Muitas tentativas seguidas. Espere um minuto e tente de novo.",
    };
    throw new ErroDaApi(
      mensagens[resposta.status] ?? "O gateway não respondeu como esperado.",
      resposta.status,
    );
  }
  const corpo: unknown = await resposta.json();
  const lido = esquema.safeParse(corpo);
  if (!lido.success) {
    throw new ErroDaApi("A resposta do gateway veio num formato inesperado.", resposta.status);
  }
  return lido.data;
}

function enviar(corpo: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(corpo),
  };
}

export function listarCenas(): Promise<TResumoDaCena[]> {
  return chamar("/demo/cenas", ResumoDaCena.array());
}

/** A cena com o mandato de referência (resposta igual para todos, guardada na CDN). */
export function rodarCena(id: string): Promise<TRespostaDaCena> {
  return chamar(`/demo/cenas/${encodeURIComponent(id)}`, RespostaDaCena);
}

/** A cena com o mandato que o visitante montou no editor. */
export function rodarCenaComAjustes(
  id: string,
  ajustes: TAjustesDoMandato,
): Promise<TRespostaDaCena> {
  return chamar(`/demo/cenas/${encodeURIComponent(id)}`, RespostaDaCena, enviar({ ajustes }));
}

export function mandatoDeReferencia(): Promise<TAjustesDoMandato> {
  return chamar("/demo/mandato", AjustesDoMandato);
}

export type PedidoDoLaboratorio = {
  texto: string;
  onde?: "avaliacao" | "mensagem";
  resposta_da_pessoa?: boolean | null;
  ajustes?: TAjustesDoMandato;
  camadas?: TCamadas;
};

export function rodarLaboratorio(pedido: PedidoDoLaboratorio): Promise<TRespostaDaCena> {
  const texto = pedido.texto.trim();
  if (!texto) {
    return Promise.reject(new ErroDaApi("Escreva um texto para o agente ler.", null));
  }
  if (texto.length > TAMANHO_MAXIMO_DO_TEXTO) {
    return Promise.reject(
      new ErroDaApi(`O texto pode ter no máximo ${TAMANHO_MAXIMO_DO_TEXTO} caracteres.`, null),
    );
  }
  return chamar("/demo/laboratorio", RespostaDaCena, enviar({ ...pedido, texto }));
}

export function metricas(): Promise<TMetricasDaSuite> {
  return chamar("/demo/metricas", MetricasDaSuite);
}
