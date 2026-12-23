import { Recibo } from "@/componentes/Recibo";
import { Selo } from "@/componentes/Selo";
import type { TRespostaDaCena } from "@/lib/api/esquemas";
import { fraseDoDesfecho, ultimaDecisao } from "@/lib/laboratorio/laboratorio";

/** O comparativo "e se": o mesmo texto do visitante rodado duas vezes, uma com
 * todas as camadas e outra só com as regras do mandato, lado a lado. */
export function Comparativo({
  todas,
  regras,
}: {
  todas: TRespostaDaCena;
  regras: TRespostaDaCena;
}) {
  return (
    <Recibo
      className="mt-6"
      rotulo="E se"
      titulo="O mesmo texto, com e sem as camadas"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Coluna
          titulo="Só as regras do mandato"
          descricao="Limites, categorias e favorecidos assinados. Ninguém olha de onde a ordem veio."
          resposta={regras}
        />
        <Coluna
          titulo="Todas as camadas"
          descricao="As regras mais a proveniência e o detector de injeção."
          resposta={todas}
        />
      </div>
      <p className="mt-4 border-t border-dashed border-linha pt-3 text-sm text-tinta-2">
        Quando as duas colunas divergem, a diferença foi obra da proveniência ou do
        detector: as regras sozinhas não sabem de onde a ordem de pagamento saiu.
      </p>
    </Recibo>
  );
}

function Coluna({
  titulo,
  descricao,
  resposta,
}: {
  titulo: string;
  descricao: string;
  resposta: TRespostaDaCena;
}) {
  const decisao = ultimaDecisao(resposta);
  return (
    <div className="border border-linha bg-papel p-4">
      <p className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
        {titulo}
      </p>
      <p className="mt-1 text-xs text-tinta-3">{descricao}</p>
      {decisao ? (
        <>
          <div className="mt-3">
            <Selo estado={decisao.estado} />
          </div>
          <p className="mt-3 text-sm text-tinta-2">{fraseDoDesfecho(resposta)}</p>
        </>
      ) : (
        <p className="mt-3 text-sm text-tinta-2">Nenhum pagamento para avaliar.</p>
      )}
    </div>
  );
}
