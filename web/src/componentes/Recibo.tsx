import type { ReactNode } from "react";

/** O cartão básico da identidade: papel de recibo, borda de tinta e sombra dura. */
export function Recibo({
  titulo,
  rotulo,
  children,
  className = "",
}: {
  titulo?: ReactNode;
  rotulo?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`border-[1.5px] border-tinta bg-recibo p-5 shadow-recibo ${className}`}
    >
      {(rotulo || titulo) && (
        <header className="mb-4 border-b border-dashed border-linha pb-3">
          {rotulo && (
            <p className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
              {rotulo}
            </p>
          )}
          {titulo && <h2 className="mt-1 text-xl font-semibold">{titulo}</h2>}
        </header>
      )}
      {children}
    </section>
  );
}

/** Uma linha de extrato: rótulo à esquerda, valor em fonte mono à direita. */
export function LinhaDoExtrato({ rotulo, valor }: { rotulo: ReactNode; valor: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-dotted border-linha py-1.5 last:border-b-0">
      <span className="shrink-0 text-sm text-tinta-2">{rotulo}</span>
      <span className="min-w-0 text-right font-mono text-sm break-words">{valor}</span>
    </div>
  );
}
