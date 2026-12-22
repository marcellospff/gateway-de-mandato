import Link from "next/link";
import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variante = "cheio" | "contorno";

const ESTILOS: Record<Variante, string> = {
  cheio: "bg-tinta text-recibo hover:bg-tinta-2",
  contorno: "border-[1.5px] border-tinta bg-transparent text-tinta hover:bg-recibo",
};

const BASE =
  "inline-flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50";

export function Botao({
  variante = "cheio",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante }) {
  return (
    <button type="button" className={`${BASE} ${ESTILOS[variante]} ${className}`} {...props} />
  );
}

export function BotaoLink({
  href,
  variante = "cheio",
  children,
}: {
  href: string;
  variante?: Variante;
  children: ReactNode;
}) {
  return (
    <Link href={href} className={`${BASE} ${ESTILOS[variante]}`}>
      {children}
    </Link>
  );
}
