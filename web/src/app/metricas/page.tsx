import type { Metadata } from "next";

import { PainelDeMetricas } from "@/componentes/metricas/PainelDeMetricas";

export const metadata: Metadata = { title: "Métricas" };

export default function Pagina() {
  return (
    <div className="mx-auto max-w-6xl px-5 py-12">
      <p className="font-mono text-xs tracking-widest text-vermelhao uppercase">
        Ablação da suíte de ataques
      </p>
      <h1 className="mt-3 text-4xl font-extrabold tracking-tight sm:text-5xl">
        Métricas
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-tinta-2">
        Quantos ataques passam com cada combinação de camadas, e quanto atrito os
        pagamentos legítimos sofrem.
      </p>
      <PainelDeMetricas />
    </div>
  );
}
