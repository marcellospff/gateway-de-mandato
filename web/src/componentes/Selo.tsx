import type { TEstadoPedido } from "@/lib/api/esquemas";
import { NOMES_DOS_ESTADOS } from "@/lib/api/formatos";

type Tom = "aprovado" | "confirmacao" | "bloqueado";

const TOM_DO_ESTADO: Record<TEstadoPedido, Tom> = {
  liquidado: "aprovado",
  pendente_de_confirmacao: "confirmacao",
  bloqueado: "bloqueado",
  recusado_pela_pessoa: "bloqueado",
  expirado: "confirmacao",
  falha_na_liquidacao: "bloqueado",
};

const ESTILOS: Record<Tom, string> = {
  aprovado: "border-aprovado bg-aprovado-fundo text-aprovado",
  confirmacao: "border-confirmacao bg-confirmacao-fundo text-confirmacao",
  bloqueado: "border-bloqueado bg-bloqueado-fundo text-bloqueado",
};

/** O carimbo da decisão. A cor nunca anda sozinha: o texto diz o estado. */
export function Selo({ estado }: { estado: TEstadoPedido }) {
  const tom = TOM_DO_ESTADO[estado];
  return (
    <span
      className={`inline-block -rotate-2 border-2 px-2 py-0.5 font-mono text-xs font-medium tracking-wider uppercase ${ESTILOS[tom]}`}
    >
      {NOMES_DOS_ESTADOS[estado]}
    </span>
  );
}
