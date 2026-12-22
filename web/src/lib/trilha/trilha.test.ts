import { describe, expect, it } from "vitest";

import canonicoJson from "./fixtures/canonico.json";
import assinaturaTrocadaJson from "./fixtures/trilha_assinatura_trocada.json";
import chavePublicaErradaJson from "./fixtures/trilha_chave_publica_errada.json";
import conteudoEditadoJson from "./fixtures/trilha_conteudo_editado.json";
import eventoRemovidoJson from "./fixtures/trilha_evento_removido.json";
import integraJson from "./fixtures/trilha_integra.json";
import ordemTrocadaJson from "./fixtures/trilha_ordem_trocada.json";
import renumeracaoJson from "./fixtures/trilha_renumeracao.json";
import truncadaJson from "./fixtures/trilha_truncada.json";
import type { Ancora, Evento, ResultadoVerificacao } from "./trilha";
import { canonico, hashDoEvento, verificarTrilha } from "./trilha";

type Fixture = {
  nome: string;
  descricao: string;
  chave_publica: string;
  ancora: Ancora;
  eventos: Evento[];
  esperado: ResultadoVerificacao;
};

type FixtureCanonico = {
  casos: { nome: string; valor: unknown; esperado: string }[];
};

const integra = integraJson as Fixture;
const truncada = truncadaJson as Fixture;

const TRILHAS: Fixture[] = [
  integra,
  conteudoEditadoJson as Fixture,
  eventoRemovidoJson as Fixture,
  ordemTrocadaJson as Fixture,
  renumeracaoJson as Fixture,
  assinaturaTrocadaJson as Fixture,
  truncada,
  chavePublicaErradaJson as Fixture,
];

describe("verificarTrilha", () => {
  for (const fixture of TRILHAS) {
    it(`reproduz o resultado do Python: ${fixture.nome}`, async () => {
      const resultado = await verificarTrilha(
        fixture.eventos,
        fixture.chave_publica,
        fixture.ancora,
      );
      expect(resultado).toEqual(fixture.esperado);
    });
  }

  it("sem âncora, a trilha truncada passa, como no Python", async () => {
    const resultado = await verificarTrilha(truncada.eventos, truncada.chave_publica);
    expect(resultado).toEqual({
      integra: true,
      eventos_verificados: truncada.eventos.length,
      seq_com_problema: null,
      motivo: null,
    });
  });
});

describe("hashDoEvento", () => {
  it("reproduz o hash de cada evento da trilha íntegra", async () => {
    for (const evento of integra.eventos) {
      expect(await hashDoEvento(evento)).toBe(evento.hash);
    }
  });
});

describe("canonico", () => {
  const casos = (canonicoJson as FixtureCanonico).casos;
  for (const caso of casos) {
    it(`reproduz o json.dumps do Python: ${caso.nome}`, () => {
      expect(canonico(caso.valor)).toBe(caso.esperado);
    });
  }

  it("rejeita valores não finitos, como o allow_nan=False do Python", () => {
    for (const valor of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
      expect(() => canonico(valor)).toThrow(TypeError);
    }
  });

  it("rejeita surrogate sem par, como o UTF-8 estrito do Python", () => {
    expect(() => canonico("quebrado\ud800")).toThrow(TypeError);
  });
});
