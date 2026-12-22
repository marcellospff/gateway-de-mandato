import type { Metadata } from "next";

import { EmConstrucao } from "@/componentes/EmConstrucao";

export const metadata: Metadata = { title: "Trilha de auditoria" };

export default function Pagina() {
  return (
    <EmConstrucao
      titulo="Trilha de auditoria"
      descricao="Cada decisão vira um evento assinado. Altere um evento e veja o seu navegador apontar onde a trilha quebrou."
    />
  );
}
