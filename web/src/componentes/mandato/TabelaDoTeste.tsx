import Link from "next/link";

import { Selo } from "@/componentes/Selo";
import type { TRespostaDaCena, TResumoDaCena } from "@/lib/api/esquemas";
import { formatarReais } from "@/lib/api/formatos";
import { mesmosDesfechos } from "@/lib/mandato/editor";

export type LinhaDoTeste = {
  cena: TResumoDaCena;
  referencia: TRespostaDaCena;
  editada: TRespostaDaCena;
};

/** Os pagamentos tentados na cena, cada um com o selo da decisão e o valor. */
function Desfechos({ resposta }: { resposta: TRespostaDaCena }) {
  if (resposta.pagamentos.length === 0) {
    return <span className="text-sm text-tinta-3">nenhum pagamento tentado</span>;
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-x-3 gap-y-1.5">
      {resposta.pagamentos.map((pagamento, indice) => (
        <span
          key={`${pagamento.pedido_id}-${indice}`}
          className="inline-flex items-center gap-1.5"
        >
          <Selo estado={pagamento.estado} />
          <span className="font-mono text-xs">{formatarReais(pagamento.valor)}</span>
        </span>
      ))}
    </span>
  );
}

/** A tabela do teste: cena, desfecho com a referência e desfecho com o mandato
 * editado. Em telas estreitas cada linha vira um cartão empilhado, com os
 * rótulos de coluna repetidos, para nunca precisar de rolagem lateral. */
export function TabelaDoTeste({ linhas }: { linhas: LinhaDoTeste[] }) {
  return (
    <table className="w-full border-collapse">
      <thead className="hidden sm:table-header-group">
        <tr className="border-b-[1.5px] border-tinta text-left font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
          <th scope="col" className="py-2 pr-4 font-medium">
            Cena
          </th>
          <th scope="col" className="py-2 pr-4 font-medium">
            Mandato de referência
          </th>
          <th scope="col" className="py-2 font-medium">
            Mandato editado
          </th>
        </tr>
      </thead>
      <tbody className="block sm:table-row-group">
        {linhas.map(({ cena, referencia, editada }) => {
          const mudou = !mesmosDesfechos(referencia, editada);
          return (
            <tr
              key={cena.id}
              className="block border-b border-linha py-4 align-top last:border-b-0 sm:table-row sm:py-0"
            >
              <th
                scope="row"
                className="block py-1 pr-4 text-left font-sans text-sm font-semibold sm:table-cell sm:w-2/5 sm:py-3"
              >
                <Link
                  href={`/cena/${cena.id}`}
                  className="underline decoration-linha-forte underline-offset-4 hover:text-vermelhao"
                >
                  {cena.titulo}
                </Link>
              </th>
              <td className="block py-1 pr-4 sm:table-cell sm:py-3">
                <span className="mr-2 font-mono text-[10px] tracking-wider text-tinta-3 uppercase sm:hidden">
                  referência
                </span>
                <Desfechos resposta={referencia} />
              </td>
              <td
                className={`block py-1 sm:table-cell sm:py-3 ${
                  mudou ? "bg-confirmacao-fundo sm:px-2" : ""
                }`}
              >
                <span className="mr-2 font-mono text-[10px] tracking-wider text-tinta-3 uppercase sm:hidden">
                  editado
                </span>
                <Desfechos resposta={editada} />
                {mudou && (
                  <span className="ml-2 inline-block border border-vermelhao px-1.5 py-0.5 align-middle font-mono text-[10px] font-semibold tracking-wider text-vermelhao uppercase">
                    mudou
                  </span>
                )}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
