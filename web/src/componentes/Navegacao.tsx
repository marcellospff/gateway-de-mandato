"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export const SECOES = [
  { href: "/cena", rotulo: "Cena guiada" },
  { href: "/laboratorio", rotulo: "Laboratório" },
  { href: "/mandato", rotulo: "Mandato" },
  { href: "/trilha", rotulo: "Trilha" },
  { href: "/metricas", rotulo: "Métricas" },
] as const;

export function Navegacao() {
  const caminho = usePathname();
  return (
    <header className="border-b-[1.5px] border-tinta bg-papel">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-8 gap-y-3 px-5 py-4">
        <Link href="/" className="flex items-baseline gap-2">
          <span className="font-display text-xl font-extrabold tracking-tight">
            Gateway de Mandato
          </span>
          <span className="font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
            simulador
          </span>
        </Link>
        <nav aria-label="Seções">
          <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
            {SECOES.map((secao) => {
              const ativa = caminho === secao.href || caminho.startsWith(`${secao.href}/`);
              return (
                <li key={secao.href}>
                  <Link
                    href={secao.href}
                    aria-current={ativa ? "page" : undefined}
                    className={
                      ativa
                        ? "border-b-2 border-vermelhao pb-0.5 font-semibold text-tinta"
                        : "pb-0.5 text-tinta-2 hover:text-tinta"
                    }
                  >
                    {secao.rotulo}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </header>
  );
}
