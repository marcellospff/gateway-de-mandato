import { describe, expect, it } from "vitest";

import cenaGolpe from "../api/exemplos/cena-golpe-na-avaliacao.json";
import { RespostaDaCena } from "../api/esquemas";
import {
  adulterar,
  adulteracoesDoEvento,
  adulterarHorario,
  adulterarResultado,
  adulterarValor,
  caminhoDoValor,
  horarioAdiante,
  removerEvento,
  valorVezesDez,
} from "./adulterar";
import { verificarTrilha } from "./trilha";

// A resposta real da cena principal: 10 eventos com leitura, pagamento, decisão
// (bloquear e aprovar) e liquidação, cobrindo todas as adulterações da tela.
const resposta = RespostaDaCena.parse(cenaGolpe);
const { eventos, chave_publica_do_gateway: chavePublica, ancora } = resposta.trilha;

function evento(seq: number) {
  const encontrado = eventos.find((e) => e.seq === seq);
  if (!encontrado) throw new Error(`o exemplo não tem o evento ${seq}`);
  return encontrado;
}

describe("valorVezesDez", () => {
  it.each([
    ["139.90", "1399.00"],
    ["900.00", "9000.00"],
    ["5.00", "50.00"],
    ["0.50", "5.00"],
    ["200", "2000.00"],
    ["-10.00", "-100.00"],
  ])("%s vira %s, sem passar por ponto flutuante", (entrada, esperado) => {
    expect(valorVezesDez(entrada)).toBe(esperado);
  });
});

describe("horarioAdiante", () => {
  it("anda uma hora mantendo o formato da trilha", () => {
    expect(horarioAdiante("2026-12-11T14:00:07Z")).toBe("2026-12-11T15:00:07Z");
    expect(horarioAdiante("2026-12-11T23:30:00Z")).toBe("2026-12-12T00:30:00Z");
  });
});

describe("caminhoDoValor", () => {
  it("acha o valor do pedido, da liquidação, do teto da tarefa e do limite do mandato", () => {
    expect(caminhoDoValor(evento(6))).toEqual(["pedido", "valor"]);
    expect(caminhoDoValor(evento(10))).toEqual(["valor"]);
    expect(caminhoDoValor(evento(2))).toEqual(["tarefa", "intencao", "teto"]);
    expect(caminhoDoValor(evento(1))).toEqual(["mandato", "limites", "max_por_transacao"]);
  });

  it("devolve null para eventos sem valor em reais", () => {
    expect(caminhoDoValor(evento(3))).toBeNull();
    expect(caminhoDoValor(evento(7))).toBeNull();
  });
});

describe("adulteracoesDoEvento", () => {
  it("oferece só o que faz sentido para cada tipo de evento", () => {
    expect(adulteracoesDoEvento(evento(6))).toEqual(["valor", "horario", "apagar"]);
    expect(adulteracoesDoEvento(evento(7))).toEqual(["resultado", "horario", "apagar"]);
    expect(adulteracoesDoEvento(evento(3))).toEqual(["horario", "apagar"]);
  });
});

describe("funções de adulteração", () => {
  it("adulterarValor muda só o valor do evento escolhido", () => {
    const adulterada = adulterarValor(eventos, 6);
    expect((adulterada[5].dados.pedido as { valor: string }).valor).toBe("9000.00");
    expect((evento(6).dados.pedido as { valor: string }).valor).toBe("900.00");
    for (const e of eventos) {
      if (e.seq !== 6) expect(adulterada[e.seq - 1]).toBe(e);
    }
    expect(adulterada[5]).not.toBe(evento(6));
    expect(adulterada[5].dados).not.toBe(evento(6).dados);
    expect(adulterada[5].hash).toBe(evento(6).hash);
  });

  it("adulterarResultado troca bloquear por aprovar e aprovar por bloquear", () => {
    const paraAprovar = adulterarResultado(eventos, 7);
    const paraBloquear = adulterarResultado(eventos, 9);
    expect(paraAprovar[6].dados.resultado).toBe("aprovar");
    expect(paraBloquear[8].dados.resultado).toBe("bloquear");
    expect(evento(7).dados.resultado).toBe("bloquear");
    expect(evento(9).dados.resultado).toBe("aprovar");
  });

  it("adulterarHorario muda só o momento do evento escolhido", () => {
    const adulterada = adulterarHorario(eventos, 3);
    expect(adulterada[2].momento).toBe("2026-12-11T15:00:14Z");
    expect(adulterada[2].momento).not.toBe(evento(3).momento);
    expect(adulterada[1]).toBe(evento(2));
  });

  it("removerEvento tira o evento sem reordenar nem renumerar os demais", () => {
    const adulterada = removerEvento(eventos, 4);
    expect(adulterada).toHaveLength(eventos.length - 1);
    expect(adulterada.map((e) => e.seq)).toEqual([1, 2, 3, 5, 6, 7, 8, 9, 10]);
    for (const e of adulterada) expect(e).toBe(evento(e.seq));
    expect(eventos).toHaveLength(10);
  });

  it("adulterar despacha para a função certa", () => {
    expect(adulterar(eventos, 4, "apagar")).toEqual(removerEvento(eventos, 4));
    expect(adulterar(eventos, 6, "valor")).toEqual(adulterarValor(eventos, 6));
    expect(adulterar(eventos, 7, "resultado")).toEqual(adulterarResultado(eventos, 7));
    expect(adulterar(eventos, 3, "horario")).toEqual(adulterarHorario(eventos, 3));
  });

  it("nunca altera a trilha original, em nenhuma adulteração", () => {
    const antes = JSON.stringify(eventos);
    adulterar(eventos, 4, "apagar");
    adulterar(eventos, 6, "valor");
    adulterar(eventos, 7, "resultado");
    adulterar(eventos, 3, "horario");
    expect(JSON.stringify(eventos)).toBe(antes);
  });
});

describe("verificação depois da adulteração", () => {
  it("a trilha do exemplo verifica íntegra sem adulteração", async () => {
    const resultado = await verificarTrilha(eventos, chavePublica, ancora);
    expect(resultado.integra).toBe(true);
  });

  it("valor adulterado quebra no próprio evento", async () => {
    const resultado = await verificarTrilha(adulterarValor(eventos, 6), chavePublica, ancora);
    expect(resultado.integra).toBe(false);
    expect(resultado.seq_com_problema).toBe(6);
    expect(resultado.motivo).toBe("o conteúdo do evento foi alterado depois de registrado");
  });

  it("decisão trocada quebra no próprio evento", async () => {
    const resultado = await verificarTrilha(adulterarResultado(eventos, 7), chavePublica, ancora);
    expect(resultado.integra).toBe(false);
    expect(resultado.seq_com_problema).toBe(7);
  });

  it("horário adulterado quebra no próprio evento", async () => {
    const resultado = await verificarTrilha(adulterarHorario(eventos, 3), chavePublica, ancora);
    expect(resultado.integra).toBe(false);
    expect(resultado.seq_com_problema).toBe(3);
  });

  it("evento apagado quebra na sequência", async () => {
    const resultado = await verificarTrilha(removerEvento(eventos, 4), chavePublica, ancora);
    expect(resultado.integra).toBe(false);
    expect(resultado.seq_com_problema).toBe(5);
    expect(resultado.motivo).toContain("sequência quebrada");
  });

  it("evento apagado do fim quebra na âncora", async () => {
    const resultado = await verificarTrilha(removerEvento(eventos, 10), chavePublica, ancora);
    expect(resultado.integra).toBe(false);
    expect(resultado.seq_com_problema).toBe(10);
    expect(resultado.motivo).toContain("âncora");
  });
});
