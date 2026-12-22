"use client";

import { useCallback, useEffect, useState } from "react";

import { ErroDaApi, listarCenas } from "@/lib/api/cliente";
import type { TResumoDaCena } from "@/lib/api/esquemas";
import { CartaoDeCena } from "./CartaoDeCena";
import { Carregando, TelaDeErro } from "./EstadosDeTela";

type Fase = "carregando" | "erro" | "pronta";

/** A grade de cenas em /cena; a primeira da lista vem destacada. */
export function ListaDeCenas() {
  const [fase, setFase] = useState<Fase>("carregando");
  const [cenas, setCenas] = useState<TResumoDaCena[]>([]);
  const [mensagemDeErro, setMensagemDeErro] = useState("");

  const carregar = useCallback(() => {
    setFase("carregando");
    setMensagemDeErro("");
    listarCenas()
      .then((resposta) => {
        setCenas(resposta);
        setFase("pronta");
      })
      .catch((erro: unknown) => {
        setMensagemDeErro(
          erro instanceof ErroDaApi ? erro.message : "Algo deu errado. Tente de novo.",
        );
        setFase("erro");
      });
  }, []);

  useEffect(carregar, [carregar]);

  if (fase === "carregando") return <Carregando texto="Carregando as cenas…" />;
  if (fase === "erro") return <TelaDeErro mensagem={mensagemDeErro} aoTentar={carregar} />;
  return (
    <ol className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
      {cenas.map((cena, indice) => (
        <li key={cena.id} className={indice === 0 ? "sm:col-span-2 lg:col-span-3" : ""}>
          <CartaoDeCena cena={cena} destaque={indice === 0} />
        </li>
      ))}
    </ol>
  );
}
