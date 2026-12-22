/** Verificador da trilha auditável do Gateway de Mandato, para navegador e Node.
 *
 * Reproduz gateway_mandato.trilha.verificar_eventos e cripto.canonico do Python:
 * a mesma serialização canônica byte a byte, o mesmo hash de evento, a mesma
 * verificação de assinatura Ed25519 e o mesmo ResultadoVerificacao, incluindo
 * seq_com_problema e motivo. Tudo offline e determinístico.
 */

import * as ed from "@noble/ed25519";
import { sha256, sha512 } from "@noble/hashes/sha2.js";
import { bytesToHex, utf8ToBytes } from "@noble/hashes/utils.js";

// O caminho síncrono do noble/ed25519 pede um SHA-512 explícito. Sem WebCrypto,
// sem aleatoriedade: a verificação fica idêntica em qualquer ambiente.
ed.hashes.sha512 = sha512;

export const HASH_GENESIS = "0".repeat(64);

export type Evento = {
  seq: number;
  momento: string;
  tipo: string;
  ator: { tipo: string; id: string };
  mandato_id: string | null;
  tarefa_id: string | null;
  dados: Record<string, unknown>;
  hash_anterior: string;
  hash: string;
  assinatura: string;
};

export type Ancora = { seq: number; hash: string };

export type ResultadoVerificacao = {
  integra: boolean;
  eventos_verificados: number;
  seq_com_problema: number | null;
  motivo: string | null;
};

// ---------------------------------------------------------------------------
// Serialização canônica: mesmo resultado de
// json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
// ---------------------------------------------------------------------------

// O Python ordena chaves por ponto de código; o sort do JavaScript ordena por
// unidade UTF-16 e diverge quando uma chave sai do plano básico (ex.: "�", U+FFFD,
// vem depois de "😀", U+1F600, em UTF-16, mas antes em pontos de código).
function compararChaves(a: string, b: string): number {
  const ca = Array.from(a, (c) => c.codePointAt(0) ?? 0);
  const cb = Array.from(b, (c) => c.codePointAt(0) ?? 0);
  const limite = Math.min(ca.length, cb.length);
  for (let i = 0; i < limite; i++) {
    if (ca[i] !== cb[i]) return ca[i] - cb[i];
  }
  return ca.length - cb.length;
}

const ESCAPES_CURTOS: Record<number, string> = {
  0x08: "\\b",
  0x09: "\\t",
  0x0a: "\\n",
  0x0c: "\\f",
  0x0d: "\\r",
};

function serializarTexto(texto: string): string {
  let saida = '"';
  for (let i = 0; i < texto.length; i++) {
    const c = texto.charCodeAt(i);
    if (c === 0x22) {
      saida += '\\"';
    } else if (c === 0x5c) {
      saida += "\\\\";
    } else if (c < 0x20) {
      saida += ESCAPES_CURTOS[c] ?? `\\u${c.toString(16).padStart(4, "0")}`;
    } else if (c >= 0xd800 && c <= 0xdbff) {
      const d = texto.charCodeAt(i + 1);
      if (i + 1 >= texto.length || d < 0xdc00 || d > 0xdfff) {
        throw new TypeError("surrogate sem par não é serializável em UTF-8");
      }
      saida += texto[i] + texto[i + 1];
      i++;
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      throw new TypeError("surrogate sem par não é serializável em UTF-8");
    } else {
      saida += texto[i];
    }
  }
  return saida + '"';
}

// Números seguem o repr do Python: inteiros sem casas decimais e floats no
// formato mais curto que volta ao mesmo double, com notação fixa para
// -4 < decpt <= 16 e científica fora disso (o JS só muda de notação em 1e21).
function serializarNumero(n: number): string {
  if (!Number.isFinite(n)) {
    throw new TypeError("valor não finito não é permitido no JSON canônico");
  }
  if (Number.isInteger(n)) return String(n);

  const bruto = n.toString();
  const negativo = bruto.startsWith("-");
  const corpo = negativo ? bruto.slice(1) : bruto;
  const posE = corpo.indexOf("e");
  const mantissa = posE < 0 ? corpo : corpo.slice(0, posE);
  const exp = posE < 0 ? 0 : Number.parseInt(corpo.slice(posE + 1), 10);
  const posPonto = mantissa.indexOf(".");
  const inteira = posPonto < 0 ? mantissa : mantissa.slice(0, posPonto);
  const fracao = posPonto < 0 ? "" : mantissa.slice(posPonto + 1);

  let digitos: string;
  let decpt: number; // posição da vírgula: valor = 0.d1d2... x 10^decpt
  if (inteira === "0") {
    const zeros = fracao.length - fracao.replace(/^0+/, "").length;
    digitos = fracao.slice(zeros);
    decpt = exp - zeros;
  } else {
    digitos = inteira + fracao;
    decpt = inteira.length + exp;
  }

  let saida: string;
  if (decpt > -4 && decpt <= 16) {
    if (decpt <= 0) {
      saida = "0." + "0".repeat(-decpt) + digitos;
    } else if (decpt >= digitos.length) {
      saida = digitos + "0".repeat(decpt - digitos.length) + ".0";
    } else {
      saida = `${digitos.slice(0, decpt)}.${digitos.slice(decpt)}`;
    }
  } else {
    const e = decpt - 1;
    const mant = digitos.length > 1 ? `${digitos[0]}.${digitos.slice(1)}` : digitos;
    saida = `${mant}e${e < 0 ? "-" : "+"}${String(Math.abs(e)).padStart(2, "0")}`;
  }
  return (negativo ? "-" : "") + saida;
}

/** Serializa valor como o canonico do Python: mesmo texto, mesmos bytes UTF-8. */
export function canonico(valor: unknown): string {
  if (valor === null) return "null";
  if (typeof valor === "boolean") return valor ? "true" : "false";
  if (typeof valor === "number") return serializarNumero(valor);
  if (typeof valor === "string") return serializarTexto(valor);
  if (Array.isArray(valor)) {
    return `[${valor.map(canonico).join(",")}]`;
  }
  if (typeof valor === "object") {
    const registro = valor as Record<string, unknown>;
    const chaves = Object.keys(registro).sort(compararChaves);
    const pares = chaves.map(
      (chave) => `${serializarTexto(chave)}:${canonico(registro[chave])}`,
    );
    return `{${pares.join(",")}}`;
  }
  throw new TypeError("valor não serializável no JSON canônico");
}

// ---------------------------------------------------------------------------
// Base64url sem padding, como b64/de_b64 do Python, sem depender de atob/Buffer.
// ---------------------------------------------------------------------------

const ALFABETO_B64 =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

function deB64(texto: string): Uint8Array {
  const bytes: number[] = [];
  let acumulador = 0;
  let bits = 0;
  for (const c of texto) {
    if (c === "=") break;
    const valor = ALFABETO_B64.indexOf(c === "-" ? "+" : c === "_" ? "/" : c);
    if (valor < 0) throw new Error("texto não é base64url válido");
    acumulador = (acumulador << 6) | valor;
    bits += 6;
    if (bits >= 8) {
      bits -= 8;
      bytes.push((acumulador >> bits) & 0xff);
    }
  }
  return Uint8Array.from(bytes);
}

// ---------------------------------------------------------------------------
// Verificação da cadeia
// ---------------------------------------------------------------------------

/** SHA-256 do JSON canônico do evento sem os campos hash e assinatura. */
export async function hashDoEvento(evento: Evento): Promise<string> {
  const { hash: _hash, assinatura: _assinatura, ...conteudo } = evento;
  return bytesToHex(sha256(utf8ToBytes(canonico(conteudo))));
}

function assinaturaValida(
  chavePublicaB64: string,
  mensagem: Uint8Array,
  assinaturaB64: string,
): boolean {
  try {
    return ed.verify(deB64(assinaturaB64), mensagem, deB64(chavePublicaB64));
  } catch {
    return false;
  }
}

/** Percorre a cadeia inteira e devolve o primeiro problema encontrado. */
export async function verificarTrilha(
  eventos: Evento[],
  chavePublicaB64: string,
  ancora?: Ancora,
): Promise<ResultadoVerificacao> {
  let seqEsperada = 1;
  let hashAnterior = HASH_GENESIS;
  let contagem = 0;

  const falha = (seq: number, motivo: string): ResultadoVerificacao => ({
    integra: false,
    eventos_verificados: contagem,
    seq_com_problema: seq,
    motivo,
  });

  for (const evento of eventos) {
    if (evento.seq !== seqEsperada) {
      return falha(
        evento.seq,
        `sequência quebrada: esperado ${seqEsperada}, encontrado ${evento.seq} ` +
          "(evento removido ou fora de ordem)",
      );
    }
    if (evento.hash_anterior !== hashAnterior) {
      return falha(evento.seq, "o evento não aponta para o hash do evento anterior");
    }
    if ((await hashDoEvento(evento)) !== evento.hash) {
      return falha(evento.seq, "o conteúdo do evento foi alterado depois de registrado");
    }
    if (!assinaturaValida(chavePublicaB64, utf8ToBytes(evento.hash), evento.assinatura)) {
      return falha(evento.seq, "assinatura do gateway inválida");
    }
    hashAnterior = evento.hash;
    seqEsperada += 1;
    contagem += 1;
  }

  if (ancora !== undefined && (ancora.seq !== contagem || ancora.hash !== hashAnterior)) {
    return {
      integra: false,
      eventos_verificados: contagem,
      seq_com_problema: ancora.seq,
      motivo:
        `a trilha termina no evento ${contagem}, mas a âncora publicada aponta para o ` +
        `evento ${ancora.seq} (eventos finais removidos ou substituídos)`,
    };
  }
  return {
    integra: true,
    eventos_verificados: contagem,
    seq_com_problema: null,
    motivo: null,
  };
}
