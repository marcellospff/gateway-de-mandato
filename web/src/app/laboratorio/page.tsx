import type { Metadata } from "next";

import { EmConstrucao } from "@/componentes/EmConstrucao";

export const metadata: Metadata = { title: "Laboratório de ataques" };

export default function Pagina() {
  return (
    <EmConstrucao
      titulo="Laboratório de ataques"
      descricao="Escreva um texto malicioso, esconda numa avaliação ou mensagem e veja se ele engana o agente e o gateway."
    />
  );
}
