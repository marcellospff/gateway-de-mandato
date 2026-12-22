import { describe, expect, it } from "vitest";

import cenaGolpe from "../api/exemplos/cena-golpe-na-avaliacao.json";
import cenaConfirmada from "../api/exemplos/cena-compra-acima-do-limiar.json";
import cenas from "../api/exemplos/cenas.json";
import laboratorioAvaliacao from "../api/exemplos/laboratorio-avaliacao.json";
import { RespostaDaCena, ResumoDaCena } from "../api/esquemas";
import {
  anuncioDoPasso,
  avancar,
  colunaDoAtor,
  limitarIndice,
  mostrarResumo,
  passosRevelados,
  podeAvancar,
  podeVoltar,
  proximaCena,
  voltar,
} from "./tocador";

const golpe = RespostaDaCena.parse(cenaGolpe);
const confirmada = RespostaDaCena.parse(cenaConfirmada);
const lista = ResumoDaCena.array().parse(cenas);

describe("tocador da cena", () => {
  it("coloca cada passo na coluna do seu ator", () => {
    expect(colunaDoAtor("pessoa")).toBe(1);
    expect(colunaDoAtor("agente")).toBe(2);
    expect(colunaDoAtor("gateway")).toBe(3);
    for (const passo of golpe.passos) {
      expect(colunaDoAtor(passo.ator)).toBeGreaterThanOrEqual(1);
      expect(colunaDoAtor(passo.ator)).toBeLessThanOrEqual(3);
    }
  });

  it("revela um passo por vez até o atual", () => {
    const total = golpe.passos.length;
    expect(passosRevelados(golpe.passos, 0, false)).toHaveLength(1);
    expect(passosRevelados(golpe.passos, 2, false).map((p) => p.numero)).toEqual([1, 2, 3]);
    expect(passosRevelados(golpe.passos, total - 1, false)).toHaveLength(total);
  });

  it("revela a história inteira no modo ver tudo", () => {
    expect(passosRevelados(golpe.passos, 0, true)).toHaveLength(golpe.passos.length);
  });

  it("avança e volta sem sair dos limites", () => {
    const total = golpe.passos.length;
    expect(avancar(0, total)).toBe(1);
    expect(avancar(total - 1, total)).toBe(total - 1);
    expect(voltar(1)).toBe(0);
    expect(voltar(0)).toBe(0);
    expect(podeAvancar(total - 1, total)).toBe(false);
    expect(podeAvancar(0, total)).toBe(true);
    expect(podeVoltar(0)).toBe(false);
  });

  it("limita o índice dentro da história", () => {
    expect(limitarIndice(-3, 8)).toBe(0);
    expect(limitarIndice(99, 8)).toBe(7);
    expect(limitarIndice(0, 0)).toBe(0);
  });

  it("mostra o resumo só no fim ou no ver tudo", () => {
    const total = golpe.passos.length;
    expect(mostrarResumo(0, total, false)).toBe(false);
    expect(mostrarResumo(total - 1, total, false)).toBe(true);
    expect(mostrarResumo(0, total, true)).toBe(true);
  });

  it("anuncia o passo atual com ator e posição", () => {
    const passo = golpe.passos[5];
    expect(anuncioDoPasso(passo, golpe.passos.length)).toBe(
      `Passo 6 de ${golpe.passos.length}, Gateway: Bloqueado`,
    );
  });

  it("aponta a próxima cena na ordem da lista e dá a volta no fim", () => {
    expect(lista).toHaveLength(12);
    expect(proximaCena(lista, "golpe-na-avaliacao")?.id).toBe("desvio-para-o-vizinho");
    expect(proximaCena(lista, "pedido-reenviado")?.id).toBe("golpe-na-avaliacao");
    expect(proximaCena(lista, "nao-existe")).toBeNull();
    expect(proximaCena([lista[0]], lista[0].id)).toBeNull();
  });

  it("aceita o passo de avaliação, que traz uma leitura", () => {
    const resposta = RespostaDaCena.parse(laboratorioAvaliacao);
    const avaliacao = resposta.passos.find((p) => p.tipo === "avaliacao");
    expect(avaliacao).toBeDefined();
    expect(avaliacao?.detalhes.leitura?.conteudo.length).toBeGreaterThan(0);
  });

  it("agrupa os atores das duas cenas de exemplo como esperado", () => {
    expect(golpe.passos.map((p) => p.ator)).toEqual([
      "pessoa",
      "pessoa",
      "agente",
      "agente",
      "agente",
      "gateway",
      "agente",
      "gateway",
    ]);
    expect(confirmada.passos.some((p) => p.tipo === "confirmacao")).toBe(true);
  });
});
