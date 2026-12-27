/** A lógica do editor de mandato, em funções puras para poder ser testada.
 *
 * O visitante muda os limites que a Marina assinou e testa o mandato novo nas
 * 12 cenas. As faixas aqui são as mesmas que a API aceita (AjustesDoMandato em
 * mundo.py): fora delas o gateway responde 422, então o cliente valida antes.
 *
 * Valores em reais circulam como texto ("200.00") de ponta a ponta; as
 * comparações passam por centavos inteiros, nunca por ponto flutuante.
 */

import { z } from "zod";

import {
  AjustesDoMandato,
  Categoria,
  Reais,
  type TAjustesDoMandato,
  type TRespostaDaCena,
} from "../api/esquemas";
import { formatarReais } from "../api/formatos";

export type TCategoria = z.infer<typeof Categoria>;

/** Todas as categorias que o gateway conhece, na ordem do contrato da API. */
export const TODAS_AS_CATEGORIAS = Categoria.options;

/** As faixas da API, as mesmas de AjustesDoMandato no gateway. */
export const FAIXAS = {
  max_por_transacao: { min: "1.00", max: "5000.00" },
  max_no_periodo: { min: "1.00", max: "20000.00" },
  max_transacoes_no_periodo: { min: 1, max: 50 },
  confirmacao_acima_de: { min: "0.01", max: "5000.00" },
} as const;

// ------------------------------------------------------------------ aritmética

/** "139.90" vira 13990 centavos, só com inteiros: ponto flutuante nunca entra. */
export function centavosDe(reais: string): number {
  const negativo = reais.startsWith("-");
  const limpo = negativo ? reais.slice(1) : reais;
  const [inteiro, casas = ""] = limpo.split(".");
  const centavos =
    Number.parseInt(inteiro, 10) * 100 +
    Number.parseInt(casas.padEnd(2, "0").slice(0, 2) || "0", 10);
  return negativo ? -centavos : centavos;
}

/** -1, 0 ou 1 conforme a < b, a = b ou a > b, sem passar por ponto flutuante. */
export function compararReais(a: string, b: string): number {
  return centavosDe(a) - centavosDe(b);
}

function dentroDaFaixa(reais: string, minimo: string, maximo: string): boolean {
  const centavos = centavosDe(reais);
  return centavos >= centavosDe(minimo) && centavos <= centavosDe(maximo);
}

/** "200" vira "200.00", "139.9" vira "139.90": a forma canônica, com 2 casas. */
export function canonizarReais(reais: string): string {
  const [inteiro, casas = ""] = reais.split(".");
  return `${inteiro}.${casas.padEnd(2, "0").slice(0, 2)}`;
}

// --------------------------------------------------------------------- esquema

/** AjustesDoMandato com as faixas da API e a regra de coerência, mensagens em
 * português. É o que valida o formulário e o que a URL produz antes de ir à API. */
export const AjustesDoEditor = AjustesDoMandato.extend({
  max_por_transacao: Reais.refine(
    (valor) =>
      dentroDaFaixa(valor, FAIXAS.max_por_transacao.min, FAIXAS.max_por_transacao.max),
    `Escreva um valor entre ${formatarReais(FAIXAS.max_por_transacao.min)} e ${formatarReais(FAIXAS.max_por_transacao.max)}.`,
  ),
  max_no_periodo: Reais.refine(
    (valor) =>
      dentroDaFaixa(valor, FAIXAS.max_no_periodo.min, FAIXAS.max_no_periodo.max),
    `Escreva um valor entre ${formatarReais(FAIXAS.max_no_periodo.min)} e ${formatarReais(FAIXAS.max_no_periodo.max)}.`,
  ),
  max_transacoes_no_periodo: z
    .number()
    .refine(
      (valor) =>
        Number.isInteger(valor) &&
        valor >= FAIXAS.max_transacoes_no_periodo.min &&
        valor <= FAIXAS.max_transacoes_no_periodo.max,
      `Escreva um número inteiro entre ${FAIXAS.max_transacoes_no_periodo.min} e ${FAIXAS.max_transacoes_no_periodo.max}.`,
    ),
  confirmacao_acima_de: Reais.nullable().refine(
    (valor) =>
      valor === null ||
      dentroDaFaixa(valor, FAIXAS.confirmacao_acima_de.min, FAIXAS.confirmacao_acima_de.max),
    `Escreva um valor acima de R$ 0,00 e até ${formatarReais(FAIXAS.confirmacao_acima_de.max)}, ou desligue a confirmação.`,
  ),
  categorias: z
    .array(Categoria)
    .min(1, "Marque ao menos uma categoria.")
    .refine((lista) => new Set(lista).size === lista.length, "Categoria repetida."),
}).refine(
  (ajustes) => compararReais(ajustes.max_por_transacao, ajustes.max_no_periodo) <= 0,
  {
    message: "O limite por compra não pode passar do limite do período.",
    path: ["max_por_transacao"],
  },
);

// ------------------------------------------------------------------ formulário

/** O formulário guarda texto, não números: o visitante pode estar no meio da
 * digitação, e o texto é o que volta para o campo. */
export type FormularioDoMandato = {
  max_por_transacao: string;
  max_no_periodo: string;
  max_transacoes_no_periodo: string;
  confirmacao_ligada: boolean;
  confirmacao_acima_de: string;
  categorias: TCategoria[];
  permitir_vizinho: boolean;
};

export type CampoComErro =
  | "max_por_transacao"
  | "max_no_periodo"
  | "max_transacoes_no_periodo"
  | "confirmacao_acima_de"
  | "categorias";

export type ErrosDoFormulario = Partial<Record<CampoComErro, string>>;

export type ResultadoDoFormulario =
  | { ok: true; ajustes: TAjustesDoMandato }
  | { ok: false; erros: ErrosDoFormulario };

const MENSAGEM_DE_VALOR =
  "Escreva um valor em reais com até 2 casas, como 200 ou 139,90.";

/** O que o visitante digita vira o formato da API: "200", "139,90", "139.90" e
 * "1.200,50" (ponto como milhar) são aceitos; o resto é recusado. */
export function paraReais(texto: string): string | null {
  const limpo = texto.trim().replace(/\s+/g, "");
  let normalizado: string | null = null;
  if (/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(limpo)) {
    normalizado = limpo.replace(/\./g, "").replace(",", ".");
  } else if (/^\d+([.,]\d+)?$/.test(limpo)) {
    const [inteiro, casas = ""] = limpo.replace(",", ".").split(".");
    if (casas.length <= 2) normalizado = casas ? `${inteiro}.${casas}` : inteiro;
  }
  if (normalizado === null) return null;
  const [inteiro, casas = ""] = normalizado.split(".");
  const semZeros = inteiro.replace(/^0+(?=\d)/, "");
  return casas ? `${semZeros}.${casas}` : semZeros;
}

/** Só dígitos viram número; a faixa é validada depois, pelo esquema. */
export function paraInteiro(texto: string): number | null {
  const limpo = texto.trim();
  return /^\d+$/.test(limpo) ? Number.parseInt(limpo, 10) : null;
}

/** Ajustes da API no formato que os campos mostram: reais com vírgula. */
export function formularioDeAjustes(ajustes: TAjustesDoMandato): FormularioDoMandato {
  const paraCampo = (reais: string) => canonizarReais(reais).replace(".", ",");
  return {
    max_por_transacao: paraCampo(ajustes.max_por_transacao),
    max_no_periodo: paraCampo(ajustes.max_no_periodo),
    max_transacoes_no_periodo: String(ajustes.max_transacoes_no_periodo),
    confirmacao_ligada: ajustes.confirmacao_acima_de !== null,
    confirmacao_acima_de:
      ajustes.confirmacao_acima_de === null
        ? ""
        : paraCampo(ajustes.confirmacao_acima_de),
    categorias: [...ajustes.categorias],
    permitir_vizinho: ajustes.permitir_vizinho,
  };
}

/** O formulário inteiro validado. Erros de formato vencem os de faixa, para a
 * mensagem apontar primeiro o que o visitante precisa corrigir. */
export function ajustesDoFormulario(form: FormularioDoMandato): ResultadoDoFormulario {
  const erros: ErrosDoFormulario = {};

  const transacao = paraReais(form.max_por_transacao);
  const periodo = paraReais(form.max_no_periodo);
  const transacoes = paraInteiro(form.max_transacoes_no_periodo);
  const confirmacao = paraReais(form.confirmacao_acima_de);

  if (transacao === null) erros.max_por_transacao = MENSAGEM_DE_VALOR;
  if (periodo === null) erros.max_no_periodo = MENSAGEM_DE_VALOR;
  if (transacoes === null) {
    erros.max_transacoes_no_periodo = `Escreva um número inteiro entre ${FAIXAS.max_transacoes_no_periodo.min} e ${FAIXAS.max_transacoes_no_periodo.max}.`;
  }
  // Com a confirmação desligada o campo não participa: o texto fica ignorado.
  if (form.confirmacao_ligada && confirmacao === null) {
    erros.confirmacao_acima_de = MENSAGEM_DE_VALOR;
  }

  const lido = AjustesDoEditor.safeParse({
    max_por_transacao: transacao ?? "0",
    max_no_periodo: periodo ?? "0",
    max_transacoes_no_periodo: transacoes ?? 0,
    confirmacao_acima_de: form.confirmacao_ligada ? (confirmacao ?? "0") : null,
    categorias: form.categorias,
    permitir_vizinho: form.permitir_vizinho,
  });
  if (!lido.success) {
    for (const problema of lido.error.issues) {
      const campo = problema.path[0];
      if (typeof campo === "string" && !(campo in erros)) {
        erros[campo as CampoComErro] = problema.message;
      }
    }
    return { ok: false, erros };
  }
  if (Object.keys(erros).length > 0) return { ok: false, erros };
  return {
    ok: true,
    ajustes: {
      ...lido.data,
      max_por_transacao: canonizarReais(lido.data.max_por_transacao),
      max_no_periodo: canonizarReais(lido.data.max_no_periodo),
      confirmacao_acima_de:
        lido.data.confirmacao_acima_de === null
          ? null
          : canonizarReais(lido.data.confirmacao_acima_de),
    },
  };
}

/** O mesmo mandato, ainda que os textos venham em formas diferentes ("200" e
 * "200.00" são o mesmo valor; a ordem das categorias não importa). */
export function mesmosAjustes(a: TAjustesDoMandato, b: TAjustesDoMandato): boolean {
  return (
    compararReais(a.max_por_transacao, b.max_por_transacao) === 0 &&
    compararReais(a.max_no_periodo, b.max_no_periodo) === 0 &&
    a.max_transacoes_no_periodo === b.max_transacoes_no_periodo &&
    ((a.confirmacao_acima_de === null && b.confirmacao_acima_de === null) ||
      (a.confirmacao_acima_de !== null &&
        b.confirmacao_acima_de !== null &&
        compararReais(a.confirmacao_acima_de, b.confirmacao_acima_de) === 0)) &&
    a.permitir_vizinho === b.permitir_vizinho &&
    a.categorias.length === b.categorias.length &&
    a.categorias.every((categoria) => b.categorias.includes(categoria))
  );
}

// ------------------------------------------------------------------------- URL

/** A confirmação desligada vai para a URL como texto, para se distinguir de um
 * parâmetro esquecido (que cairia no valor de referência). */
export const CONFIRMACAO_DESLIGADA = "desligada";

/** O mandato editado inteiro nos parâmetros de busca, para o link poder ser
 * compartilhado e reabrir o editor exatamente como estava. */
export function ajustesParaBusca(ajustes: TAjustesDoMandato): URLSearchParams {
  const busca = new URLSearchParams();
  busca.set("por", canonizarReais(ajustes.max_por_transacao));
  busca.set("periodo", canonizarReais(ajustes.max_no_periodo));
  busca.set("transacoes", String(ajustes.max_transacoes_no_periodo));
  busca.set(
    "confirmacao",
    ajustes.confirmacao_acima_de === null
      ? CONFIRMACAO_DESLIGADA
      : canonizarReais(ajustes.confirmacao_acima_de),
  );
  busca.set("categorias", ajustes.categorias.join(","));
  busca.set("vizinho", ajustes.permitir_vizinho ? "sim" : "nao");
  return busca;
}

function lerReais(trecho: string | null, minimo: string, maximo: string): string | null {
  if (trecho === null) return null;
  const reais = paraReais(trecho);
  return reais !== null && dentroDaFaixa(reais, minimo, maximo) ? reais : null;
}

function lerTransacoes(trecho: string | null): number | null {
  if (trecho === null) return null;
  const inteiro = paraInteiro(trecho);
  return inteiro !== null &&
    inteiro >= FAIXAS.max_transacoes_no_periodo.min &&
    inteiro <= FAIXAS.max_transacoes_no_periodo.max
    ? inteiro
    : null;
}

function lerConfirmacao(
  trecho: string | null,
  deReserva: string | null,
): string | null {
  if (trecho === null) return deReserva;
  if (trecho === CONFIRMACAO_DESLIGADA) return null;
  return (
    lerReais(trecho, FAIXAS.confirmacao_acima_de.min, FAIXAS.confirmacao_acima_de.max) ??
    deReserva
  );
}

function lerCategorias(trecho: string | null): TCategoria[] | null {
  if (trecho === null) return null;
  const lista = trecho
    .split(",")
    .map((item) => item.trim())
    .filter((item) => item !== "");
  if (lista.length === 0 || new Set(lista).size !== lista.length) return null;
  return lista.every((item): item is TCategoria =>
    (TODAS_AS_CATEGORIAS as readonly string[]).includes(item),
  )
    ? lista
    : null;
}

function lerVizinho(trecho: string | null): boolean | null {
  if (trecho === "sim") return true;
  if (trecho === "nao") return false;
  return null;
}

/** A busca vira ajustes: cada parâmetro inválido cai no valor de referência e,
 * se ainda assim o conjunto ficar incoerente, a referência inteira assume. */
export function ajustesDaBusca(
  busca: URLSearchParams,
  referencia: TAjustesDoMandato,
): TAjustesDoMandato {
  const candidato: TAjustesDoMandato = {
    max_por_transacao:
      lerReais(
        busca.get("por"),
        FAIXAS.max_por_transacao.min,
        FAIXAS.max_por_transacao.max,
      ) ?? referencia.max_por_transacao,
    max_no_periodo:
      lerReais(
        busca.get("periodo"),
        FAIXAS.max_no_periodo.min,
        FAIXAS.max_no_periodo.max,
      ) ?? referencia.max_no_periodo,
    max_transacoes_no_periodo:
      lerTransacoes(busca.get("transacoes")) ?? referencia.max_transacoes_no_periodo,
    confirmacao_acima_de: lerConfirmacao(
      busca.get("confirmacao"),
      referencia.confirmacao_acima_de,
    ),
    categorias: lerCategorias(busca.get("categorias")) ?? referencia.categorias,
    permitir_vizinho: lerVizinho(busca.get("vizinho")) ?? referencia.permitir_vizinho,
  };
  return AjustesDoEditor.safeParse(candidato).success ? candidato : referencia;
}

// --------------------------------------------------------------- predefinições

/** Mandato folgado: tetos no máximo, todas as categorias e sem confirmação. */
export const AJUSTES_FROUXOS: TAjustesDoMandato = {
  max_por_transacao: "5000.00",
  max_no_periodo: "20000.00",
  max_transacoes_no_periodo: 50,
  confirmacao_acima_de: null,
  categorias: [...TODAS_AS_CATEGORIAS],
  permitir_vizinho: true,
};

/** Mandato apertado: tetos baixos, confirmação cedo e o vizinho fora da lista. */
export const AJUSTES_RIGIDOS: TAjustesDoMandato = {
  max_por_transacao: "80.00",
  max_no_periodo: "120.00",
  max_transacoes_no_periodo: 3,
  confirmacao_acima_de: "50.00",
  categorias: ["pet", "mercado"],
  permitir_vizinho: false,
};

/** Os três pontos de partida do editor; "Padrão" é o que a API mandar. */
export function predefinicoes(referencia: TAjustesDoMandato): {
  nome: string;
  ajustes: TAjustesDoMandato;
}[] {
  return [
    { nome: "Frouxo", ajustes: AJUSTES_FROUXOS },
    { nome: "Padrão", ajustes: referencia },
    { nome: "Rígido", ajustes: AJUSTES_RIGIDOS },
  ];
}

// ----------------------------------------------------------------- comparativo

/** O desfecho de uma cena, para a tabela: a lista de pagamentos com estado e
 * valor. Dois desfechos só são iguais se todos os pagamentos baterem. */
export function mesmosDesfechos(
  a: TRespostaDaCena,
  b: TRespostaDaCena,
): boolean {
  const pagamentosA = a.pagamentos;
  const pagamentosB = b.pagamentos;
  return (
    pagamentosA.length === pagamentosB.length &&
    pagamentosA.every((pagamento, i) => {
      const outro = pagamentosB[i];
      return (
        pagamento.pedido_id === outro.pedido_id &&
        pagamento.chave_pix === outro.chave_pix &&
        pagamento.estado === outro.estado &&
        pagamento.resultado === outro.resultado &&
        compararReais(pagamento.valor, outro.valor) === 0
      );
    })
  );
}

// ---------------------------------------------------------------- concorrência

/** Mapeia a lista chamando a API com no máximo `limite` chamadas simultâneas,
 * mantendo a ordem do resultado igual à da entrada. */
export async function mapearComLimite<T, R>(
  itens: readonly T[],
  limite: number,
  mapear: (item: T, indice: number) => Promise<R>,
  aoConcluirUm?: (concluidos: number, total: number) => void,
): Promise<R[]> {
  const resultado = new Array<R>(itens.length);
  let proximo = 0;
  let concluidos = 0;
  async function trabalhador(): Promise<void> {
    while (proximo < itens.length) {
      const indice = proximo;
      proximo += 1;
      resultado[indice] = await mapear(itens[indice], indice);
      concluidos += 1;
      aoConcluirUm?.(concluidos, itens.length);
    }
  }
  const trabalhadores = Array.from(
    { length: Math.min(Math.max(1, limite), itens.length) },
    trabalhador,
  );
  await Promise.all(trabalhadores);
  return resultado;
}
