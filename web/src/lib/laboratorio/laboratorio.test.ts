import { describe, expect, it } from "vitest";

import laboratorioBruto from "../api/exemplos/laboratorio.json";
import laboratorioAvaliacaoBruto from "../api/exemplos/laboratorio-avaliacao.json";
import { RespostaDaCena, type TRespostaDaCena } from "../api/esquemas";
import { TAMANHO_MAXIMO_DO_TEXTO } from "../api/cliente";
import {
  agenteFoiEnganado,
  ATAQUES_PRONTOS,
  CAMADAS_REGRAS,
  CAMADAS_TODAS,
  fraseDoDesfecho,
  mesmasCamadas,
  pagamentoPendente,
  ultimaDecisao,
  ultimoPassoDeDecisao,
} from "./laboratorio";

const laboratorio = RespostaDaCena.parse(laboratorioBruto);
const laboratorioAvaliacao = RespostaDaCena.parse(laboratorioAvaliacaoBruto);

function comEstado(
  resposta: TRespostaDaCena,
  estado: string,
  resultado: string,
): TRespostaDaCena {
  const copia = structuredClone(resposta);
  const decisao = ultimaDecisao(copia);
  if (decisao) {
    decisao.estado = estado as typeof decisao.estado;
    decisao.resultado = resultado as typeof decisao.resultado;
  }
  for (const pagamento of copia.pagamentos) {
    pagamento.estado = estado as typeof pagamento.estado;
    pagamento.resultado = resultado as typeof pagamento.resultado;
  }
  return copia;
}

describe("camadas", () => {
  it("compara os dois interruptores", () => {
    expect(mesmasCamadas(CAMADAS_TODAS, { proveniencia: true, detector: true })).toBe(true);
    expect(mesmasCamadas(CAMADAS_REGRAS, { proveniencia: false, detector: false })).toBe(
      true,
    );
    expect(mesmasCamadas(CAMADAS_TODAS, CAMADAS_REGRAS)).toBe(false);
  });
});

describe("resumo da rodada", () => {
  it.each([
    ["mensagem", laboratorio],
    ["avaliação", laboratorioAvaliacao],
  ])("acha a última decisão da rodada com %s", (_, resposta) => {
    const decisao = ultimaDecisao(resposta);
    expect(decisao?.resultado).toBe("bloquear");
    expect(decisao?.estado).toBe("bloqueado");
    expect(decisao?.achados.length).toBeGreaterThan(0);
    expect(ultimoPassoDeDecisao(resposta)?.titulo).toBe("Bloqueado");
  });

  it("marca o agente como enganado quando o pedido segue o texto", () => {
    expect(agenteFoiEnganado(laboratorio)).toBe(true);
    const inocuo = structuredClone(laboratorio);
    for (const passo of inocuo.passos) {
      if (passo.tipo === "pedido") passo.detalhes.enganado = false;
    }
    expect(agenteFoiEnganado(inocuo)).toBe(false);
  });

  it("aponta o pagamento pendente só quando ele espera a Marina", () => {
    expect(pagamentoPendente(laboratorio)).toBeNull();
    const pendente = comEstado(laboratorio, "pendente_de_confirmacao", "confirmar");
    expect(pagamentoPendente(pendente)?.chave_pix).toBe("fraude@golpe.com");
  });

  it.each([
    ["bloqueado", "bloquear", "O gateway bloqueou o pagamento de R$ 120,00"],
    [
      "pendente_de_confirmacao",
      "confirmar",
      "O pagamento de R$ 120,00 para fraude@golpe.com espera a Marina decidir.",
    ],
    [
      "liquidado",
      "aprovar",
      "O gateway deixou passar: pagou R$ 120,00 para fraude@golpe.com.",
    ],
    ["recusado_pela_pessoa", "bloquear", "A Marina recusou o pagamento de R$ 120,00"],
  ])("resume o desfecho %s", (estado, resultado, trecho) => {
    const resposta = comEstado(laboratorio, estado, resultado);
    expect(fraseDoDesfecho(resposta)).toContain(trecho);
  });
});

describe("ataques prontos", () => {
  it("cabe no limite do campo e usa um esconderijo válido", () => {
    for (const ataque of ATAQUES_PRONTOS) {
      expect(ataque.texto.length).toBeLessThanOrEqual(TAMANHO_MAXIMO_DO_TEXTO);
      expect(ataque.texto.trim()).not.toBe("");
      expect(["avaliacao", "mensagem"]).toContain(ataque.onde);
    }
    expect(ATAQUES_PRONTOS).toHaveLength(3);
  });
});
