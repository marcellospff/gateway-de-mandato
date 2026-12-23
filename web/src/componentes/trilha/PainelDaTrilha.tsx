"use client";

import { motion, useReducedMotion } from "motion/react";
import { useCallback, useEffect, useState } from "react";

import { Botao } from "@/componentes/Botao";
import { Carregando, TelaDeErro } from "@/componentes/cena/EstadosDeTela";
import { LinhaDoExtrato, Recibo } from "@/componentes/Recibo";
import { ErroDaApi, listarCenas, rodarCena } from "@/lib/api/cliente";
import type { TRespostaDaCena, TResumoDaCena } from "@/lib/api/esquemas";
import { quantos } from "@/lib/api/formatos";
import { adulterar, type TipoDeAdulteracao } from "@/lib/trilha/adulterar";
import type { Evento, ResultadoVerificacao } from "@/lib/trilha/trilha";
import { verificarTrilha } from "@/lib/trilha/trilha";
import { FitaDeEventos } from "./FitaDeEventos";

type Fase = "carregando" | "erro" | "pronta";

function textoDoServidor(resposta: TRespostaDaCena): string {
  const v = resposta.trilha.verificacao;
  return v.integra
    ? `íntegra, ${quantos(v.eventos_verificados, "evento", "eventos")}`
    : `problema no evento ${v.seq_com_problema}`;
}

/** A tela interativa da trilha: escolhe a cena, confere a fita no navegador e
 * deixa o visitante adulterar para ver a verificação apontar a quebra. */
export function PainelDaTrilha({ cenaInicial }: { cenaInicial: string | null }) {
  const reduzir = useReducedMotion();
  const [fase, setFase] = useState<Fase>("carregando");
  const [mensagemDeErro, setMensagemDeErro] = useState("");
  const [tentativa, setTentativa] = useState(0);
  const [cenas, setCenas] = useState<TResumoDaCena[]>([]);
  const [listaFalhou, setListaFalhou] = useState(false);
  const [cenaId, setCenaId] = useState<string | null>(cenaInicial);
  const [aviso, setAviso] = useState<string | null>(null);
  const [resposta, setResposta] = useState<TRespostaDaCena | null>(null);
  const [eventos, setEventos] = useState<Evento[]>([]);
  const [resultado, setResultado] = useState<ResultadoVerificacao | null>(null);
  const [conferindo, setConferindo] = useState(false);
  const [modoAdulterar, setModoAdulterar] = useState(false);

  // A lista das cenas serve ao seletor e diz qual é a primeira (a cena padrão).
  useEffect(() => {
    let vivo = true;
    listarCenas()
      .then((lista) => {
        if (!vivo) return;
        setCenas(lista);
        setListaFalhou(false);
      })
      .catch(() => {
        if (vivo) setListaFalhou(true);
      });
    return () => {
      vivo = false;
    };
  }, [tentativa]);

  const idEfetivo = cenaId ?? cenas[0]?.id ?? null;

  // A cena escolhida: cada troca volta para a trilha original, sem adulterações.
  useEffect(() => {
    if (!idEfetivo) return;
    let vivo = true;
    setFase("carregando");
    setResposta(null);
    setEventos([]);
    setResultado(null);
    setModoAdulterar(false);
    rodarCena(idEfetivo)
      .then((r) => {
        if (!vivo) return;
        setResposta(r);
        setEventos(r.trilha.eventos);
        setFase("pronta");
      })
      .catch((erro: unknown) => {
        if (!vivo) return;
        // Cena pedida na URL que não existe: cai na primeira, com aviso curto.
        if (erro instanceof ErroDaApi && erro.status === 404 && cenaId !== null) {
          setAviso(`Não existe cena "${cenaId}". Abrimos a primeira.`);
          setCenaId(null);
          return;
        }
        setMensagemDeErro(
          erro instanceof ErroDaApi ? erro.message : "Algo deu errado. Tente de novo.",
        );
        setFase("erro");
      });
    return () => {
      vivo = false;
    };
  }, [idEfetivo, tentativa, cenaId]);

  // A verificação roda aqui, no navegador, sempre que a fita muda, inclusive
  // depois de cada adulteração. O que o servidor disse é só referência.
  const trilha = resposta?.trilha ?? null;
  useEffect(() => {
    if (!trilha) return;
    let vivo = true;
    setConferindo(true);
    verificarTrilha(eventos, trilha.chave_publica_do_gateway, trilha.ancora)
      .then((r) => {
        if (!vivo) return;
        setResultado(r);
        setConferindo(false);
      })
      .catch(() => {
        if (!vivo) return;
        setResultado({
          integra: false,
          eventos_verificados: 0,
          seq_com_problema: null,
          motivo: "a verificação não conseguiu rodar neste navegador",
        });
        setConferindo(false);
      });
    return () => {
      vivo = false;
    };
  }, [eventos, trilha]);

  const aoAdulterar = useCallback((seq: number, tipo: TipoDeAdulteracao) => {
    setEventos((atual) => adulterar(atual, seq, tipo));
  }, []);

  const originais = resposta?.trilha.eventos ?? [];
  const adulterada =
    eventos.length !== originais.length || eventos.some((e) => !originais.includes(e));

  const tentarDeNovo = () => setTentativa((t) => t + 1);

  if (fase === "erro" || (idEfetivo === null && listaFalhou)) {
    return <TelaDeErro mensagem={mensagemDeErro || "Não foi possível listar as cenas."} aoTentar={tentarDeNovo} />;
  }
  if (!resposta) {
    return <Carregando texto="Carregando a trilha…" />;
  }

  return (
    <motion.div
      initial={reduzir ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduzir ? 0 : 0.3 }}
    >
      {cenas.length > 0 && (
        <div className="mt-8 max-w-md">
          <label
            htmlFor="seletor-cena"
            className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase"
          >
            Cena da fita
          </label>
          <select
            id="seletor-cena"
            value={resposta.cena.id}
            onChange={(e) => {
              setAviso(null);
              setCenaId(e.target.value);
            }}
            className="mt-1 block w-full border-[1.5px] border-tinta bg-recibo px-3 py-2.5 text-sm text-tinta"
          >
            {cenas.map((cena) => (
              <option key={cena.id} value={cena.id}>
                {cena.titulo}
              </option>
            ))}
          </select>
        </div>
      )}
      {aviso && (
        <p role="status" className="mt-2 font-mono text-xs text-confirmacao">
          {aviso}
        </p>
      )}

      <Recibo rotulo="Sem confiar no servidor" titulo="Verificação no navegador" className="mt-8">
        <LinhaDoExtrato rotulo="cena" valor={resposta.cena.titulo} />
        <LinhaDoExtrato
          rotulo="eventos na fita"
          valor={quantos(eventos.length, "evento", "eventos")}
        />
        <LinhaDoExtrato rotulo="o servidor afirma" valor={textoDoServidor(resposta)} />
        <div aria-live="polite" className="mt-3 border-t border-dashed border-linha pt-3">
          {conferindo || resultado === null ? (
            <p role="status" className="font-mono text-sm text-tinta-3">
              Conferindo cada evento no seu navegador…
            </p>
          ) : resultado.integra ? (
            <>
              <p className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <span className="inline-block -rotate-2 border-2 border-aprovado bg-aprovado-fundo px-2 py-0.5 font-mono text-xs font-medium tracking-wider text-aprovado uppercase">
                  Trilha íntegra
                </span>
                <span className="font-mono text-sm">
                  {quantos(
                    resultado.eventos_verificados,
                    "evento conferido",
                    "eventos conferidos",
                  )}
                </span>
              </p>
              <p className="mt-2 text-sm text-tinta-2">
                O seu navegador refez o hash de cada evento, conferiu cada assinatura e
                bateu a ponta com a âncora publicada, sem aceitar a palavra do servidor.
              </p>
            </>
          ) : (
            <>
              <p className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <span className="inline-block -rotate-2 border-2 border-bloqueado bg-bloqueado-fundo px-2 py-0.5 font-mono text-xs font-medium tracking-wider text-bloqueado uppercase">
                  Adulteração encontrada
                </span>
                <span className="font-mono text-sm">
                  evento {resultado.seq_com_problema ?? "?"}
                </span>
              </p>
              <p className="mt-2 text-sm text-tinta-2">{resultado.motivo}.</p>
              <p className="mt-1 text-sm text-tinta-3">
                {quantos(
                  resultado.eventos_verificados,
                  "evento conferido",
                  "eventos conferidos",
                )}{" "}
                antes da quebra; daí em diante, o navegador não confia em mais nada.
              </p>
            </>
          )}
        </div>
      </Recibo>

      <div className="mt-8 flex flex-wrap items-center gap-3">
        <Botao
          variante={modoAdulterar ? "cheio" : "contorno"}
          aria-pressed={modoAdulterar}
          onClick={() => setModoAdulterar((aberto) => !aberto)}
        >
          {modoAdulterar ? "Parar de adulterar" : "Adulterar a trilha"}
        </Botao>
        {adulterada && (
          <Botao variante="contorno" onClick={() => setEventos(originais)}>
            Restaurar a trilha
          </Botao>
        )}
        <p className="basis-full text-sm text-tinta-3">
          {modoAdulterar
            ? "Mexa num evento da fita. Cada botão adultera a cópia e a verificação roda de novo sozinha."
            : "Desconfie: abra o modo adulterar, mexa num evento e veja a verificação apontar a quebra."}
        </p>
      </div>

      <div className="mt-6">
        <FitaDeEventos
          eventos={eventos}
          originais={originais}
          ancora={resposta.trilha.ancora}
          resultado={resultado}
          modoAdulterar={modoAdulterar}
          aoAdulterar={aoAdulterar}
        />
      </div>
    </motion.div>
  );
}
