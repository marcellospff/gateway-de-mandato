/** Interruptor de camada do gateway. Botão com `role="switch"`: atende Espaço e
 * Enter como qualquer botão, e o estado também aparece em texto, nunca só na cor. */
export function Interruptor({
  rotulo,
  descricao,
  ligado,
  travado = false,
  aoMudar,
}: {
  rotulo: string;
  descricao: string;
  ligado: boolean;
  travado?: boolean;
  aoMudar?: (ligado: boolean) => void;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={ligado}
      disabled={travado}
      onClick={() => aoMudar?.(!ligado)}
      className="flex w-full items-start gap-3 border border-linha bg-papel p-3 text-left enabled:cursor-pointer enabled:hover:border-linha-forte disabled:opacity-70"
    >
      <span
        aria-hidden="true"
        className={`mt-0.5 flex h-6 w-11 shrink-0 items-center border-[1.5px] border-tinta p-0.5 ${
          ligado ? "justify-end bg-tinta" : "justify-start bg-recibo"
        }`}
      >
        <span className={`h-4 w-4 ${ligado ? "bg-recibo" : "bg-tinta-3"}`} />
      </span>
      <span className="min-w-0">
        <span className="flex flex-wrap items-baseline gap-x-2">
          <span className="font-semibold">{rotulo}</span>
          <span className="font-mono text-[11px] tracking-wider text-tinta-3 uppercase">
            {travado ? "sempre ligada" : ligado ? "ligada" : "desligada"}
          </span>
        </span>
        <span className="mt-1 block text-sm text-tinta-2">{descricao}</span>
      </span>
    </button>
  );
}
