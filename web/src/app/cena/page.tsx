import type { Metadata } from "next";

import { ListaDeCenas } from "@/componentes/cena/ListaDeCenas";

export const metadata: Metadata = { title: "Cena guiada" };

export default function Pagina() {
  return (
    <div className="mx-auto max-w-6xl px-5 py-12">
      <p className="font-mono text-xs tracking-widest text-vermelhao uppercase">
        Doze situações
      </p>
      <h1 className="mt-3 text-4xl font-extrabold tracking-tight sm:text-5xl">
        Cena guiada
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-tinta-2">
        Acompanhe o agente da Marina passo a passo e veja o que o gateway decide em
        cada situação.
      </p>
      <ListaDeCenas />
    </div>
  );
}
