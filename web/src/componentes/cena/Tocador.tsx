"use client";

import { motion, useReducedMotion } from "motion/react";
import { notFound } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { Botao } from "@/componentes/Botao";
import { ErroDaApi, listarCenas, rodarCena } from "@/lib/api/cliente";
import type { TRespostaDaCena, TResumoDaCena } from "@/lib/api/esquemas";
import {
  ATORES,
  anuncioDoPasso,
  avancar,
  colunaDoAtor,
  mostrarResumo,
  NOMES_DOS_ATORES,
  passosRevelados,
  podeAvancar,
  podeVoltar,
  proximaCena,
  voltar,
} from "@/lib/cena/tocador";
import { CartaoDoPasso } from "./CartaoDoPasso";
import { Carregando, TelaDeErro } from "./EstadosDeTela";
import { ResumoFinal } from "./ResumoFinal";

type Fase = "carregando" | "erro" | "nao-existe" | "pronta";

/** O tocador da cena: revela um passo por vez, com teclado e modo "ver tudo". */
export function Tocador({ id }: { id: string }) {
  const reduzir = useReducedMotion();
  const [fase, setFase] = useState<Fase>("carregando");
  const [cena, setCena] = useState<TRespostaDaCena | null>(null);
  const [cenas, setCenas] = useState<TResumoDaCena[]>([]);
  const [mensagemDeErro, setMensagemDeErro] = useState("");
  const [atual, setAtual] = useState(0);
  const [verTudo, setVerTudo] = useState(false);

  const carregar = useCallback(() => {
    setFase("carregando");
    setMensagemDeErro("");
    rodarCena(id)
      .then((resposta) => {
        setCena(resposta);
        setFase("pronta");
      })
      .catch((erro: unknown) => {
        if (erro instanceof ErroDaApi && erro.status === 404) {
          setFase("nao-existe");
          return;
        }
        setMensagemDeErro(
          erro instanceof ErroDaApi ? erro.message : "Algo deu errado. Tente de novo.",
        );
        setFase("erro");
      });
    // A lista só serve para o link "próxima cena"; se ela falhar, a cena abre assim mesmo.
    listarCenas()
      .then(setCenas)
      .catch(() => setCenas([]));
  }, [id]);

  useEffect(carregar, [carregar]);

  const total = cena?.passos.length ?? 0;
  const irPara = useCallback(
    (indice: number) => {
      setVerTudo(false);
      setAtual(indice);
    },
    [],
  );

  useEffect(() => {
    function aoTeclar(evento: KeyboardEvent) {
      if (evento.altKey || evento.ctrlKey || evento.metaKey) return;
      const alvo = evento.target;
      if (
        alvo instanceof HTMLElement &&
        (alvo.tagName === "INPUT" ||
          alvo.tagName === "TEXTAREA" ||
          alvo.tagName === "SELECT" ||
          alvo.isContentEditable)
      ) {
        return;
      }
      if (evento.key === "ArrowRight") {
        evento.preventDefault();
        irPara(avancar(atual, total));
      } else if (evento.key === "ArrowLeft") {
        evento.preventDefault();
        irPara(voltar(atual));
      }
    }
    window.addEventListener("keydown", aoTeclar);
    return () => window.removeEventListener("keydown", aoTeclar);
  }, [atual, total, irPara]);

  const primeiroRender = useRef(true);
  const fim = mostrarResumo(atual, total, verTudo);
  useEffect(() => {
    if (primeiroRender.current) {
      primeiroRender.current = false;
      return;
    }
    const destino = verTudo
      ? document.getElementById("passos")
      : fim
        ? document.getElementById("resumo-final")
        : document.getElementById(`passo-${atual + 1}`);
    destino?.scrollIntoView({
      behavior: reduzir ? "auto" : "smooth",
      block: "nearest",
    });
  }, [atual, verTudo, fim, reduzir]);

  if (fase === "nao-existe") notFound();
  if (fase === "carregando") {
    return (
      <div className="mx-auto max-w-6xl px-5 py-16">
        <Carregando texto="Rodando a cena no gateway…" />
      </div>
    );
  }
  if (fase === "erro" || !cena) {
    return (
      <div className="mx-auto max-w-3xl px-5 py-16">
        <TelaDeErro mensagem={mensagemDeErro} aoTentar={carregar} />
      </div>
    );
  }

  const revelados = passosRevelados(cena.passos, atual, verTudo);
  const passoAtual = cena.passos[atual];

  return (
    <div className="mx-auto max-w-6xl px-5 pt-12 pb-28">
      <p className="font-mono text-xs tracking-widest text-vermelhao uppercase">
        Cena guiada
      </p>
      <h1 className="mt-3 max-w-3xl text-4xl font-extrabold tracking-tight sm:text-5xl">
        {cena.cena.titulo}
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-tinta-2">{cena.cena.resumo}</p>
      {cena.cena.etiquetas.length > 0 && (
        <ul className="mt-4 flex flex-wrap gap-1.5" aria-label="Etiquetas">
          {cena.cena.etiquetas.map((etiqueta) => (
            <li
              key={etiqueta}
              className="border border-linha-forte px-1.5 py-0.5 font-mono text-[10px] tracking-wider text-tinta-2 uppercase"
            >
              {etiqueta}
            </li>
          ))}
        </ul>
      )}

      <p aria-live="polite" className="sr-only">
        {verTudo
          ? `História completa aberta, ${total} passos.`
          : anuncioDoPasso(passoAtual, total)}
      </p>

      <div
        id="passos"
        role="list"
        aria-label="Passos da cena"
        className="mt-10 lg:grid lg:grid-cols-3 lg:gap-x-6"
      >
        {ATORES.map((ator) => (
          <div
            key={ator}
            aria-hidden="true"
            className="hidden lg:block lg:self-start"
            style={{ gridColumnStart: colunaDoAtor(ator), gridRowStart: 1 }}
          >
            <p className="border-b-2 border-tinta pb-2 font-mono text-xs tracking-widest text-tinta-2 uppercase">
              {NOMES_DOS_ATORES[ator]}
            </p>
          </div>
        ))}
        {revelados.map((passo) => (
          <div
            key={passo.numero}
            role="listitem"
            className="mt-5 lg:mt-4 lg:self-start"
            style={{
              gridColumnStart: colunaDoAtor(passo.ator),
              gridRowStart: passo.numero + 1,
            }}
          >
            <motion.div
              initial={reduzir ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: reduzir ? 0 : 0.3 }}
            >
              <CartaoDoPasso
                passo={passo}
                atual={!verTudo && passo.numero - 1 === atual}
              />
            </motion.div>
          </div>
        ))}
      </div>

      <div className="fixed inset-x-0 bottom-0 z-40 border-t-[1.5px] border-tinta bg-papel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-3 px-5 py-3">
          <Botao
            variante="contorno"
            disabled={!podeVoltar(atual)}
            onClick={() => irPara(voltar(atual))}
          >
            Voltar
          </Botao>
          <Botao
            disabled={!podeAvancar(atual, total)}
            onClick={() => irPara(avancar(atual, total))}
          >
            Próximo
          </Botao>
          <Botao variante="contorno" onClick={() => setVerTudo((aberto) => !aberto)}>
            {verTudo ? "Ver passo a passo" : "Ver tudo"}
          </Botao>
          <p className="ml-auto text-sm text-tinta-3">
            <span className="font-mono">
              {verTudo ? `${total} passos abertos` : `passo ${atual + 1} de ${total}`}
            </span>
            <span className="hidden sm:inline"> · as setas ← → também funcionam</span>
          </p>
        </div>
      </div>

      {fim && (
        <motion.div
          id="resumo-final"
          initial={reduzir ? false : { opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reduzir ? 0 : 0.3 }}
        >
          <ResumoFinal cena={cena} proxima={proximaCena(cenas, cena.cena.id)} />
        </motion.div>
      )}
    </div>
  );
}
