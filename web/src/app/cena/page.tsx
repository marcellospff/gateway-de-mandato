import type { Metadata } from "next";

import { EmConstrucao } from "@/componentes/EmConstrucao";

export const metadata: Metadata = { title: "Cena guiada" };

export default function Pagina() {
  return (
    <EmConstrucao
      titulo="Cena guiada"
      descricao="Acompanhe o agente da Marina passo a passo, em doze situações, e veja o que o gateway decide em cada uma."
    />
  );
}
