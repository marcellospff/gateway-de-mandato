import { describe, expect, it } from "vitest";

import cenaGolpe from "../api/exemplos/cena-golpe-na-avaliacao.json";
import { RespostaDaCena } from "../api/esquemas";
import { adulterarResultado, adulterarValor, removerEvento } from "./adulterar";
import { estadoDoElo } from "./elos";
import { verificarTrilha } from "./trilha";

const resposta = RespostaDaCena.parse(cenaGolpe);
const { eventos, chave_publica_do_gateway: chavePublica, ancora } = resposta.trilha;

describe("estadoDoElo", () => {
  it("trilha íntegra: todos os elos conferem", async () => {
    const resultado = await verificarTrilha(eventos, chavePublica, ancora);
    for (const evento of eventos) {
      expect(estadoDoElo(evento.seq, resultado)).toBe("confere");
    }
  });

  it("valor mudado: quebra o elo do evento seguinte e não confere os demais", async () => {
    const resultado = await verificarTrilha(adulterarValor(eventos, 6), chavePublica, ancora);
    expect(estadoDoElo(5, resultado)).toBe("confere");
    expect(estadoDoElo(6, resultado)).toBe("confere");
    expect(estadoDoElo(7, resultado)).toBe("quebrado");
    expect(estadoDoElo(8, resultado)).toBe("nao-conferido");
    expect(estadoDoElo(10, resultado)).toBe("nao-conferido");
  });

  it("decisão trocada: quebra o elo do evento seguinte", async () => {
    const resultado = await verificarTrilha(
      adulterarResultado(eventos, 7),
      chavePublica,
      ancora,
    );
    expect(estadoDoElo(7, resultado)).toBe("confere");
    expect(estadoDoElo(8, resultado)).toBe("quebrado");
    expect(estadoDoElo(9, resultado)).toBe("nao-conferido");
  });

  it("evento do meio apagado: o elo do próprio evento com problema quebra", async () => {
    const resultado = await verificarTrilha(removerEvento(eventos, 4), chavePublica, ancora);
    expect(resultado.seq_com_problema).toBe(5);
    expect(estadoDoElo(3, resultado)).toBe("confere");
    expect(estadoDoElo(5, resultado)).toBe("quebrado");
    expect(estadoDoElo(6, resultado)).toBe("nao-conferido");
  });

  it("último evento apagado: nenhum elo quebra, quem acusa é a âncora", async () => {
    const resultado = await verificarTrilha(removerEvento(eventos, 10), chavePublica, ancora);
    expect(resultado.seq_com_problema).toBe(10);
    for (const evento of removerEvento(eventos, 10)) {
      expect(estadoDoElo(evento.seq, resultado)).toBe("confere");
    }
  });
});
