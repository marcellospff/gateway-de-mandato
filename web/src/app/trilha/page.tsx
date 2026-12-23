import type { Metadata } from "next";

import { Recibo } from "@/componentes/Recibo";
import { PainelDaTrilha } from "@/componentes/trilha/PainelDaTrilha";

export const metadata: Metadata = { title: "Trilha de auditoria" };

export default async function Pagina({
  searchParams,
}: {
  searchParams: Promise<{ cena?: string | string[] }>;
}) {
  const { cena } = await searchParams;
  const cenaInicial = Array.isArray(cena) ? (cena[0] ?? null) : (cena ?? null);
  return (
    <div className="mx-auto max-w-6xl px-5 py-12">
      <p className="font-mono text-xs tracking-widest text-vermelhao uppercase">
        À prova de adulteração
      </p>
      <h1 className="mt-3 text-4xl font-extrabold tracking-tight sm:text-5xl">
        Trilha de auditoria
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-tinta-2">
        Cada decisão do gateway vira um evento assinado e encadeado ao anterior, como
        recibos pregados numa fita. O seu navegador confere a fita inteira e, se você
        adulterar um evento, aponta onde a corrente quebrou.
      </p>
      <div className="mx-auto max-w-3xl">
        <PainelDaTrilha key={cenaInicial ?? "padrao"} cenaInicial={cenaInicial} />
        <Recibo
          rotulo="Em linguagem simples"
          titulo="Por que ninguém consegue mexer na trilha"
          className="mt-10"
        >
          <ul className="list-disc space-y-3 pl-5 text-tinta-2">
            <li>
              <strong className="font-semibold text-tinta">Hash encadeado.</strong> Cada
              evento vira uma impressão digital (o hash) e carrega a impressão do evento
              anterior. Mudar qualquer letra de um evento muda a impressão dele, e ela
              deixa de encaixar com o que o evento seguinte guardou.
            </li>
            <li>
              <strong className="font-semibold text-tinta">Assinatura.</strong> O gateway
              assina cada evento com a chave privada dele. A assinatura só vale para
              aquele conteúdo exato: trocou um número, ela para de valer.
            </li>
            <li>
              <strong className="font-semibold text-tinta">Âncora.</strong> A impressão
              do último evento é publicada separado. Apagar eventos do fim também
              aparece, porque a ponta da fita deixa de bater com a âncora.
            </li>
          </ul>
        </Recibo>
      </div>
    </div>
  );
}
