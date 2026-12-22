import type { Metadata } from "next";

import { EmConstrucao } from "@/componentes/EmConstrucao";

export const metadata: Metadata = { title: "Editor de mandato" };

export default function Pagina() {
  return (
    <EmConstrucao
      titulo="Editor de mandato"
      descricao="Mude os limites, as categorias e a confirmação, e veja como as mesmas cenas terminam com outro mandato."
    />
  );
}
