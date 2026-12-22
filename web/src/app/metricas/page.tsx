import type { Metadata } from "next";

import { EmConstrucao } from "@/componentes/EmConstrucao";

export const metadata: Metadata = { title: "Métricas" };

export default function Pagina() {
  return (
    <EmConstrucao
      titulo="Métricas"
      descricao="Quantos ataques passam com cada combinação de camadas, e quanto atrito os pagamentos legítimos sofrem."
    />
  );
}
