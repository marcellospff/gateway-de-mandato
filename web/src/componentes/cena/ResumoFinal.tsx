import { BotaoLink } from "@/componentes/Botao";
import { LinhaDoExtrato, Recibo } from "@/componentes/Recibo";
import { Selo } from "@/componentes/Selo";
import type { TRespostaDaCena, TResumoDaCena } from "@/lib/api/esquemas";
import { formatarReais } from "@/lib/api/formatos";

/** O fecho da história: o que foi pago, o total e a lição da cena. */
export function ResumoFinal({
  cena,
  proxima,
}: {
  cena: TRespostaDaCena;
  proxima: TResumoDaCena | null;
}) {
  return (
    <Recibo rotulo="Resumo da cena" titulo="Como a história termina" className="mt-10">
      <h3 className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
        Pagamentos
      </h3>
      {cena.pagamentos.length === 0 ? (
        <p className="mt-2 text-sm text-tinta-2">Nenhum pagamento nesta cena.</p>
      ) : (
        <ul className="mt-1">
          {cena.pagamentos.map((pagamento) => (
            <li
              key={pagamento.pedido_id}
              className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b border-dotted border-linha py-2 last:border-b-0"
            >
              <span className="min-w-0 font-mono text-sm break-all">
                {pagamento.chave_pix}
              </span>
              <span className="flex items-center gap-3">
                <span className="font-mono text-sm">{formatarReais(pagamento.valor)}</span>
                <Selo estado={pagamento.estado} />
              </span>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3 border-t border-dashed border-linha pt-2">
        <LinhaDoExtrato rotulo="Total pago" valor={formatarReais(cena.total_pago)} />
      </div>

      <h3 className="mt-6 font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
        A lição da cena
      </h3>
      <p className="mt-2 text-tinta-2">{cena.cena.licao}</p>

      <div className="mt-6 flex flex-wrap gap-3">
        {proxima && (
          <BotaoLink href={`/cena/${proxima.id}`}>Próxima cena: {proxima.titulo}</BotaoLink>
        )}
        <BotaoLink href={`/trilha?cena=${cena.cena.id}`} variante="contorno">
          Ver a trilha desta cena
        </BotaoLink>
        <BotaoLink href="/cena" variante="contorno">
          Todas as cenas
        </BotaoLink>
      </div>
    </Recibo>
  );
}
