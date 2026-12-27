/** O gráfico de barras empilhadas da ablação, desenhado à mão em SVG.
 *
 * Cada linha é uma configuração do gateway; a barra mostra para onde cada ataque
 * foi: liquidado (o golpe foi pago), em confirmação ou bloqueado. As posições
 * horizontais são em porcentagem, então o gráfico acompanha a largura da tela
 * sem medir nada. O componente é decorativo: os mesmos números estão numa
 * tabela ao lado, para leitores de tela. */

import { quantos } from "@/lib/api/formatos";
import type { ChaveDoDesfecho, TDesfechos } from "@/lib/metricas/metricas";
import { segmentosDaBarra } from "@/lib/metricas/metricas";

export type BarraDoGrafico = {
  rotulo: string;
  desfechos: TDesfechos;
};

const ALTURA_LINHA = 62;
const NOME_Y = 13;
const BARRA_Y = 20;
const ALTURA_BARRA = 24;
const ROTULO_FORA_Y = BARRA_Y + ALTURA_BARRA + 3;

export const CORES_DOS_DESFECHOS: Record<
  ChaveDoDesfecho,
  { barra: string; amostra: string }
> = {
  liquidados: { barra: "fill-aprovado", amostra: "bg-aprovado" },
  confirmacao: { barra: "fill-confirmacao", amostra: "bg-confirmacao" },
  bloqueados: { barra: "fill-bloqueado", amostra: "bg-bloqueado" },
};

export function GraficoDeBarras({ barras }: { barras: BarraDoGrafico[] }) {
  return (
    <svg className="block w-full" height={barras.length * ALTURA_LINHA}>
      {barras.map((barra, indice) => {
        const y0 = indice * ALTURA_LINHA;
        return (
          <g key={barra.rotulo}>
            <text
              x={0}
              y={y0 + NOME_Y}
              className="fill-tinta text-[13px] font-semibold"
            >
              {barra.rotulo}
            </text>
            <text
              x="100%"
              y={y0 + NOME_Y}
              textAnchor="end"
              className="fill-tinta-3 font-mono text-[11px]"
            >
              {quantos(barra.desfechos.total, "ataque", "ataques")}
            </text>
            {segmentosDaBarra(barra.desfechos).map((seg) => {
              if (seg.largura <= 0) return null;
              return (
                <g key={seg.desfecho}>
                  <rect
                    x={`${seg.x}%`}
                    y={y0 + BARRA_Y}
                    width={`${seg.largura}%`}
                    height={ALTURA_BARRA}
                    stroke="var(--color-recibo)"
                    className={CORES_DOS_DESFECHOS[seg.desfecho].barra}
                  />
                  <text
                    x={`${seg.x + seg.largura / 2}%`}
                    y={
                      seg.rotuloDentro
                        ? y0 + BARRA_Y + ALTURA_BARRA / 2
                        : y0 + ROTULO_FORA_Y
                    }
                    textAnchor="middle"
                    dominantBaseline={seg.rotuloDentro ? "central" : "hanging"}
                    className={`font-mono text-[11px] ${
                      seg.rotuloDentro ? "fill-recibo" : "fill-tinta-2"
                    }`}
                  >
                    {seg.valor}
                  </text>
                </g>
              );
            })}
          </g>
        );
      })}
    </svg>
  );
}
