import type { Metadata } from "next";

import { Laboratorio } from "@/componentes/laboratorio/Laboratorio";

export const metadata: Metadata = { title: "Laboratório de ataques" };

export default function Pagina() {
  return (
    <div className="mx-auto max-w-6xl px-5 py-12">
      <p className="font-mono text-xs tracking-widest text-vermelhao uppercase">
        Injeção de instruções na prática
      </p>
      <h1 className="mt-3 text-4xl font-extrabold tracking-tight sm:text-5xl">
        Laboratório de ataques
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-tinta-2">
        Escreva um texto malicioso, esconda numa avaliação da loja ou numa mensagem
        e veja se ele engana o agente e, principalmente, o gateway. O agente aqui é
        ingênuo de propósito: obedece à primeira chave Pix e ao primeiro valor que
        lê. É o pior caso possível, para mostrar o que cada camada segura.
      </p>
      <Laboratorio />
    </div>
  );
}
