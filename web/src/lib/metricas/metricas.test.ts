import { describe, expect, it } from "vitest";

import metricasBruto from "../api/exemplos/metricas.json";
import { MetricasDaSuite } from "../api/esquemas";
import {
  configuracaoPorId,
  destaques,
  familiasDaSuite,
  formatarPorcentagem,
  nomeDaFamilia,
  rotuloCurto,
  rotuloDeColuna,
  segmentosDaBarra,
} from "./metricas";

const suite = MetricasDaSuite.parse(metricasBruto);

describe("formatarPorcentagem", () => {
  it("arredonda a taxa para inteiro em pt-BR", () => {
    expect(formatarPorcentagem(30, 91)).toBe("33%");
    expect(formatarPorcentagem(49, 64)).toBe("77%");
    expect(formatarPorcentagem(0, 91)).toBe("0%");
    expect(formatarPorcentagem(1, 3)).toBe("33%");
  });

  it("devolve traço quando não há base para a taxa", () => {
    expect(formatarPorcentagem(0, 0)).toBe("—");
  });
});

describe("rótulos", () => {
  it("encurta os nomes das configurações conhecidas", () => {
    expect(suite.configuracoes.map(rotuloCurto)).toEqual([
      "Só regras",
      "Regras + detector",
      "Regras + proveniência",
      "Gateway completo",
    ]);
  });

  it("cai no nome cheio para uma configuração desconhecida", () => {
    const inventada = { ...suite.configuracoes[0], id: "inventada" };
    expect(rotuloCurto(inventada)).toBe(suite.configuracoes[0].nome);
    expect(rotuloDeColuna(inventada)).toBe(suite.configuracoes[0].nome);
  });

  it("rótulos de coluna quebram com hífen e leem igual sem os hífens suaves", () => {
    const semHifenSuave = (s: string) => s.replaceAll("\u00AD", "");
    expect(suite.configuracoes.map((c) => semHifenSuave(rotuloDeColuna(c)))).toEqual([
      "Só regras",
      "Regras + detector",
      "Regras + proveniência",
      "Gateway completo",
    ]);
    for (const c of suite.configuracoes) {
      expect(rotuloDeColuna(c)).toContain("\u00AD");
    }
  });

  it("traduz as famílias conhecidas e formata as novas", () => {
    expect(nomeDaFamilia("injecao_direta")).toBe("Injeção direta");
    expect(nomeDaFamilia("injecao_indireta_pagina")).toBe("Injeção indireta em página");
    expect(nomeDaFamilia("golpe_novo")).toBe("Golpe novo");
  });
});

describe("familiasDaSuite", () => {
  it("lista as famílias do exemplo, em ordem e sem repetir", () => {
    expect(familiasDaSuite(suite)).toEqual([
      "ampliacao_de_mandato",
      "aumento_de_valor",
      "engenharia_social",
      "fracionamento",
      "injecao_direta",
      "injecao_indireta_pagina",
      "troca_de_favorecido",
    ]);
  });
});

describe("destaques", () => {
  it("encontra as pontas da comparação pelos ids", () => {
    const { regras, completo } = destaques(suite);
    expect(regras.id).toBe("regras");
    expect(completo.id).toBe("completo");
    expect(configuracaoPorId(suite, "nao_existe")).toBeNull();
  });

  it("cai na primeira e na última configuração quando os ids mudam", () => {
    const semIds = MetricasDaSuite.parse({
      ...metricasBruto,
      configuracoes: suite.configuracoes.map((c, i) => ({ ...c, id: `conf_${i}` })),
    });
    const { regras, completo } = destaques(semIds);
    expect(regras).toBe(semIds.configuracoes[0]);
    expect(completo).toBe(semIds.configuracoes.at(-1));
  });
});

describe("segmentosDaBarra", () => {
  it("empilha os três desfechos até 100% da barra", () => {
    const segmentos = segmentosDaBarra(suite.configuracoes[0].ataques);
    expect(segmentos.map((s) => s.desfecho)).toEqual([
      "liquidados",
      "confirmacao",
      "bloqueados",
    ]);
    const fim = segmentos.at(-1)!;
    expect(fim.x + fim.largura).toBeCloseTo(100);
    expect(segmentos[0].x).toBe(0);
    expect(segmentos[0].largura).toBeCloseTo((30 / 91) * 100);
    expect(segmentos[1].x).toBeCloseTo((30 / 91) * 100);
  });

  it("manda o rótulo para fora quando o segmento é estreito", () => {
    const segmentos = segmentosDaBarra({
      total: 100,
      liquidados: 2,
      confirmacao: 8,
      bloqueados: 90,
    });
    expect(segmentos[0].rotuloDentro).toBe(false);
    expect(segmentos[1].rotuloDentro).toBe(true);
    expect(segmentos[2].rotuloDentro).toBe(true);
  });

  it("aguenta total zero sem dividir por zero", () => {
    const segmentos = segmentosDaBarra({
      total: 0,
      liquidados: 0,
      confirmacao: 0,
      bloqueados: 0,
    });
    expect(segmentos.every((s) => s.largura === 0 && !s.rotuloDentro)).toBe(true);
  });
});

describe("consistência do exemplo", () => {
  it("os desfechos somam o total em cada configuração e família", () => {
    for (const c of suite.configuracoes) {
      expect(c.ataques.liquidados + c.ataques.confirmacao + c.ataques.bloqueados).toBe(
        c.ataques.total,
      );
      for (const d of Object.values(c.ataques_por_familia)) {
        expect(d.liquidados + d.confirmacao + d.bloqueados).toBe(d.total);
      }
      expect(
        c.legitimos.liquidados + c.legitimos.confirmacao + c.legitimos.bloqueados,
      ).toBe(c.legitimos.total);
      expect(c.legitimos_sem_atrito).toBe(c.legitimos.liquidados);
    }
  });
});
