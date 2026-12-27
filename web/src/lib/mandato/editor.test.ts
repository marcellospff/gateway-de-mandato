import { describe, expect, it } from "vitest";

import cenaComAjustesBruto from "../api/exemplos/cena-com-ajustes.json";
import cenaGolpeBruto from "../api/exemplos/cena-golpe-na-avaliacao.json";
import mandatoBruto from "../api/exemplos/mandato.json";
import { AjustesDoMandato, RespostaDaCena } from "../api/esquemas";
import {
  AJUSTES_FROUXOS,
  AJUSTES_RIGIDOS,
  AjustesDoEditor,
  ajustesDaBusca,
  ajustesDoFormulario,
  ajustesParaBusca,
  canonizarReais,
  centavosDe,
  compararReais,
  CONFIRMACAO_DESLIGADA,
  formularioDeAjustes,
  mapearComLimite,
  mesmosAjustes,
  mesmosDesfechos,
  paraInteiro,
  paraReais,
  predefinicoes,
  TODAS_AS_CATEGORIAS,
  type FormularioDoMandato,
} from "./editor";

const referencia = AjustesDoMandato.parse(mandatoBruto);
const cenaComAjustes = RespostaDaCena.parse(cenaComAjustesBruto);
const cenaGolpe = RespostaDaCena.parse(cenaGolpeBruto);

describe("paraReais", () => {
  it.each([
    ["200", "200"],
    ["139,90", "139.90"],
    ["139.90", "139.90"],
    ["1.200,50", "1200.50"],
    ["20.000", "20000"],
    [" 45,00 ", "45.00"],
    ["007,50", "7.50"],
  ])("normaliza %s para %s", (digitado, esperado) => {
    expect(paraReais(digitado)).toBe(esperado);
  });

  it.each(["abc", "12,345", "1.2.3", "", "-50", "12.3.45", "R$ 100"])(
    "recusa %s",
    (digitado) => {
      expect(paraReais(digitado)).toBeNull();
    },
  );
});

describe("centavosDe e compararReais", () => {
  it("converte para centavos sem ponto flutuante", () => {
    expect(centavosDe("139.90")).toBe(13990);
    expect(centavosDe("200")).toBe(20000);
    expect(centavosDe("0.01")).toBe(1);
  });

  it("compara valores com textos diferentes", () => {
    expect(compararReais("200.00", "200")).toBe(0);
    expect(compararReais("9", "5000")).toBeLessThan(0);
    expect(compararReais("200.01", "200.00")).toBeGreaterThan(0);
  });
});

describe("paraInteiro", () => {
  it("só aceita dígitos", () => {
    expect(paraInteiro("5")).toBe(5);
    expect(paraInteiro(" 12 ")).toBe(12);
    expect(paraInteiro("5,5")).toBeNull();
    expect(paraInteiro("cinco")).toBeNull();
    expect(paraInteiro("")).toBeNull();
  });
});

describe("canonizarReais", () => {
  it("sempre escreve duas casas", () => {
    expect(canonizarReais("200")).toBe("200.00");
    expect(canonizarReais("139.9")).toBe("139.90");
    expect(canonizarReais("45.00")).toBe("45.00");
  });
});

describe("AjustesDoEditor", () => {
  it("aceita o mandato de referência e as predefinições", () => {
    expect(AjustesDoEditor.safeParse(referencia).success).toBe(true);
    expect(AjustesDoEditor.safeParse(AJUSTES_FROUXOS).success).toBe(true);
    expect(AjustesDoEditor.safeParse(AJUSTES_RIGIDOS).success).toBe(true);
  });

  it.each([
    ["limite por compra zerado", { max_por_transacao: "0" }],
    ["limite por compra acima do teto", { max_por_transacao: "5001.00" }],
    ["limite do período acima do teto", { max_no_periodo: "20001.00" }],
    ["transações demais", { max_transacoes_no_periodo: 51 }],
    ["transações a menos", { max_transacoes_no_periodo: 0 }],
    ["confirmação zerada", { confirmacao_acima_de: "0" }],
    ["confirmação acima do teto", { confirmacao_acima_de: "5001.00" }],
    ["sem categoria", { categorias: [] }],
    ["categoria repetida", { categorias: ["pet", "pet"] }],
  ])("recusa %s", (_, trecho) => {
    expect(AjustesDoEditor.safeParse({ ...referencia, ...trecho }).success).toBe(false);
  });

  it("exige o limite por compra dentro do limite do período", () => {
    const incoerente = { ...referencia, max_por_transacao: "400.00", max_no_periodo: "300.00" };
    const lido = AjustesDoEditor.safeParse(incoerente);
    expect(lido.success).toBe(false);
    if (!lido.success) {
      expect(lido.error.issues.map((i) => i.path[0])).toContain("max_por_transacao");
    }
  });
});

describe("formulário", () => {
  it("converte ajustes para o formulário e de volta sem perder nada", () => {
    const form = formularioDeAjustes(referencia);
    expect(form.max_por_transacao).toBe("200,00");
    expect(form.confirmacao_ligada).toBe(true);
    const resultado = ajustesDoFormulario(form);
    expect(resultado.ok).toBe(true);
    if (resultado.ok) expect(mesmosAjustes(resultado.ajustes, referencia)).toBe(true);
  });

  it("aponta erro por campo, em português", () => {
    const form = formularioDeAjustes(referencia);
    const resultado = ajustesDoFormulario({
      ...form,
      max_por_transacao: "muito",
      max_no_periodo: "90000",
      max_transacoes_no_periodo: "5,5",
      categorias: [],
    });
    expect(resultado.ok).toBe(false);
    if (!resultado.ok) {
      expect(resultado.erros.max_por_transacao).toContain("reais");
      expect(resultado.erros.max_no_periodo).toContain("20.000,00");
      expect(resultado.erros.max_transacoes_no_periodo).toContain("inteiro");
      expect(resultado.erros.categorias).toContain("categoria");
    }
  });

  it("ignora o texto da confirmação quando ela está desligada", () => {
    const form: FormularioDoMandato = {
      ...formularioDeAjustes(referencia),
      confirmacao_ligada: false,
      confirmacao_acima_de: "texto qualquer",
    };
    const resultado = ajustesDoFormulario(form);
    expect(resultado.ok).toBe(true);
    if (resultado.ok) expect(resultado.ajustes.confirmacao_acima_de).toBeNull();
  });

  it("barra o limite por compra acima do limite do período", () => {
    const form = formularioDeAjustes({
      ...referencia,
      max_por_transacao: "400.00",
      max_no_periodo: "300.00",
    });
    const resultado = ajustesDoFormulario(form);
    expect(resultado.ok).toBe(false);
    if (!resultado.ok) {
      expect(resultado.erros.max_por_transacao).toContain("período");
    }
  });
});

describe("mesmosAjustes", () => {
  it("reconhece o mesmo mandato em formas diferentes", () => {
    expect(
      mesmosAjustes(referencia, { ...referencia, max_por_transacao: "200" }),
    ).toBe(true);
    expect(
      mesmosAjustes(referencia, {
        ...referencia,
        categorias: [...referencia.categorias].reverse(),
      }),
    ).toBe(true);
  });

  it("percebe qualquer diferença", () => {
    for (const trecho of [
      { max_por_transacao: "201.00" },
      { max_transacoes_no_periodo: 6 },
      { confirmacao_acima_de: null },
      { permitir_vizinho: false },
      { categorias: ["pet" as const] },
    ]) {
      expect(mesmosAjustes(referencia, { ...referencia, ...trecho })).toBe(false);
    }
  });
});

describe("busca da URL", () => {
  it("escreve e lê o mandato inteiro de volta", () => {
    for (const ajustes of [referencia, AJUSTES_FROUXOS, AJUSTES_RIGIDOS]) {
      const lido = ajustesDaBusca(ajustesParaBusca(ajustes), referencia);
      expect(mesmosAjustes(lido, ajustes)).toBe(true);
    }
  });

  it("marca a confirmação desligada", () => {
    const busca = ajustesParaBusca({ ...referencia, confirmacao_acima_de: null });
    expect(busca.get("confirmacao")).toBe(CONFIRMACAO_DESLIGADA);
    expect(ajustesDaBusca(busca, referencia).confirmacao_acima_de).toBeNull();
  });

  it("cada valor inválido cai no mandato de referência", () => {
    const busca = new URLSearchParams(
      "por=99999&periodo=abc&transacoes=0&confirmacao=nada&categorias=pet,xyz&vizinho=talvez",
    );
    const lido = ajustesDaBusca(busca, referencia);
    expect(mesmosAjustes(lido, referencia)).toBe(true);
  });

  it("um conjunto incoerente cai no mandato de referência inteiro", () => {
    const busca = new URLSearchParams("por=4000&periodo=3000");
    const lido = ajustesDaBusca(busca, referencia);
    expect(lido).toEqual(referencia);
  });

  it("parâmetros ausentes herdam a referência, o resto vem da URL", () => {
    const busca = new URLSearchParams("por=150&vizinho=nao");
    const lido = ajustesDaBusca(busca, referencia);
    expect(lido.max_por_transacao).toBe("150");
    expect(lido.permitir_vizinho).toBe(false);
    expect(lido.max_no_periodo).toBe(referencia.max_no_periodo);
    expect(lido.categorias).toEqual(referencia.categorias);
  });
});

describe("predefinicoes", () => {
  it("traz Frouxo, Padrão e Rígido dentro das faixas", () => {
    const lista = predefinicoes(referencia);
    expect(lista.map((p) => p.nome)).toEqual(["Frouxo", "Padrão", "Rígido"]);
    for (const predefinicao of lista) {
      expect(AjustesDoEditor.safeParse(predefinicao.ajustes).success).toBe(true);
    }
    expect(lista[1].ajustes).toBe(referencia);
  });

  it("o frouxo liga todas as categorias", () => {
    expect(AJUSTES_FROUXOS.categorias).toHaveLength(TODAS_AS_CATEGORIAS.length);
  });
});

describe("mesmosDesfechos", () => {
  it("reconhece desfechos iguais", () => {
    expect(mesmosDesfechos(cenaComAjustes, cenaComAjustes)).toBe(true);
  });

  it("percebe mudança de estado e de quantidade de pagamentos", () => {
    const mudou = structuredClone(cenaComAjustes);
    mudou.pagamentos[0].estado = "liquidado";
    expect(mesmosDesfechos(cenaComAjustes, mudou)).toBe(false);

    const semPagamento = structuredClone(cenaComAjustes);
    semPagamento.pagamentos = [];
    expect(mesmosDesfechos(cenaComAjustes, semPagamento)).toBe(false);
  });

  it("compara cenas diferentes sem erro", () => {
    expect(mesmosDesfechos(cenaComAjustes, cenaGolpe)).toBe(false);
  });
});

describe("mapearComLimite", () => {
  it("mantém a ordem do resultado", async () => {
    const itens = Array.from({ length: 10 }, (_, i) => i);
    const resultado = await mapearComLimite(itens, 3, async (item) => {
      await new Promise((resolver) => setTimeout(resolver, (10 - item) % 4));
      return item * 2;
    });
    expect(resultado).toEqual(itens.map((i) => i * 2));
  });

  it("nunca passa do limite de chamadas simultâneas", async () => {
    let ativas = 0;
    let pico = 0;
    const itens = Array.from({ length: 12 }, (_, i) => i);
    await mapearComLimite(itens, 3, async () => {
      ativas += 1;
      pico = Math.max(pico, ativas);
      await new Promise((resolver) => setTimeout(resolver, 5));
      ativas -= 1;
    });
    expect(pico).toBeLessThanOrEqual(3);
    expect(pico).toBeGreaterThan(1);
  });

  it("avisa o progresso a cada item concluído", async () => {
    const marcacoes: number[] = [];
    await mapearComLimite(
      [1, 2, 3, 4],
      2,
      async (item) => item,
      (concluidos, total) => marcacoes.push(concluidos / total),
    );
    expect(marcacoes).toEqual([0.25, 0.5, 0.75, 1]);
  });
});
