import { describe, expect, it } from "vitest";

import cenaComAjustes from "./exemplos/cena-com-ajustes.json";
import cenaConfirmada from "./exemplos/cena-compra-acima-do-limiar.json";
import cenaGolpe from "./exemplos/cena-golpe-na-avaliacao.json";
import cenas from "./exemplos/cenas.json";
import laboratorio from "./exemplos/laboratorio.json";
import laboratorioAvaliacao from "./exemplos/laboratorio-avaliacao.json";
import mandato from "./exemplos/mandato.json";
import metricas from "./exemplos/metricas.json";
import {
  AjustesDoMandato,
  MetricasDaSuite,
  RespostaDaCena,
  ResumoDaCena,
} from "./esquemas";
import { encurtarHash, formatarReais } from "./formatos";
import { verificarTrilha } from "../trilha/trilha";

describe("contrato com a API pública", () => {
  it("aceita a lista de cenas", () => {
    expect(ResumoDaCena.array().parse(cenas)).toHaveLength(12);
  });

  it("aceita o mandato de referência", () => {
    expect(AjustesDoMandato.parse(mandato).max_por_transacao).toBe("200.00");
  });

  it("aceita as métricas", () => {
    const m = MetricasDaSuite.parse(metricas);
    expect(m.configuracoes.map((c) => c.id)).toEqual([
      "regras",
      "regras_detector",
      "regras_proveniencia",
      "completo",
    ]);
  });

  it.each([
    ["golpe na avaliação", cenaGolpe],
    ["compra confirmada", cenaConfirmada],
    ["cena com ajustes", cenaComAjustes],
    ["laboratório", laboratorio],
    ["laboratório com avaliação", laboratorioAvaliacao],
  ])("aceita a resposta da %s e a trilha verifica íntegra no navegador", async (_, bruto) => {
    const resposta = RespostaDaCena.parse(bruto);
    const resultado = await verificarTrilha(
      resposta.trilha.eventos,
      resposta.trilha.chave_publica_do_gateway,
      resposta.trilha.ancora,
    );
    expect(resultado.integra).toBe(true);
    expect(resultado.eventos_verificados).toBe(resposta.trilha.eventos.length);
  });

  it("recusa uma resposta com valor em reais fora do formato", () => {
    const quebrada = structuredClone(cenaGolpe) as { total_pago: unknown };
    quebrada.total_pago = 139.9;
    expect(RespostaDaCena.safeParse(quebrada).success).toBe(false);
  });
});

describe("formatos", () => {
  it("formata reais sem passar por ponto flutuante", () => {
    expect(formatarReais("139.90")).toBe("R$ 139,90");
    expect(formatarReais("1200.5")).toBe("R$ 1.200,50");
    expect(formatarReais("0")).toBe("R$ 0,00");
  });

  it("encurta hashes", () => {
    expect(encurtarHash("a".repeat(64))).toBe("aaaaaaaa…aaaaaaaa");
  });
});
