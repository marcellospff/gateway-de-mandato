import type { Metadata } from "next";
import { Suspense } from "react";

import { Carregando } from "@/componentes/cena/EstadosDeTela";
import { EditorDeMandato } from "@/componentes/mandato/EditorDeMandato";

export const metadata: Metadata = { title: "Editor de mandato" };

export default function Pagina() {
  return (
    <div className="mx-auto max-w-6xl px-5 py-12">
      <p className="font-mono text-xs tracking-widest text-vermelhao uppercase">
        As regras que a Marina assinou
      </p>
      <h1 className="mt-3 text-4xl font-extrabold tracking-tight sm:text-5xl">
        Editor de mandato
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-tinta-2">
        Mude os limites, as categorias e a confirmação do mandato da Marina e
        teste nas 12 cenas: cada uma termina como terminaria se ela tivesse
        assinado o seu mandato.
      </p>
      <Suspense fallback={<Carregando texto="Carregando o mandato da Marina…" />}>
        <EditorDeMandato />
      </Suspense>
    </div>
  );
}
