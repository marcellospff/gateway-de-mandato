"use client";

import { motion, useReducedMotion } from "motion/react";
import Link from "next/link";

import type { TResumoDaCena } from "@/lib/api/esquemas";

/** Um cartão da lista de cenas. A primeira da lista vem em destaque. */
export function CartaoDeCena({
  cena,
  destaque,
}: {
  cena: TResumoDaCena;
  destaque: boolean;
}) {
  const reduzir = useReducedMotion();
  return (
    <motion.article
      initial={reduzir ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduzir ? 0 : 0.25 }}
      className="h-full"
    >
      <Link
        href={`/cena/${cena.id}`}
        className={`block h-full border-[1.5px] bg-recibo p-5 transition-transform hover:-translate-y-0.5 ${
          destaque ? "border-vermelhao shadow-recibo" : "border-tinta hover:shadow-recibo"
        }`}
      >
        {cena.etiquetas.length > 0 && (
          <ul className="flex flex-wrap gap-1.5" aria-label="Etiquetas">
            {cena.etiquetas.map((etiqueta) => (
              <li
                key={etiqueta}
                className="border border-linha-forte px-1.5 py-0.5 font-mono text-[10px] tracking-wider text-tinta-2 uppercase"
              >
                {etiqueta}
              </li>
            ))}
          </ul>
        )}
        <h2
          className={`mt-3 font-semibold ${destaque ? "text-2xl sm:text-3xl" : "text-xl"}`}
        >
          {cena.titulo}
        </h2>
        <p className={`mt-2 text-tinta-2 ${destaque ? "text-lg" : "text-sm"}`}>
          {cena.resumo}
        </p>
        <p className="mt-4 font-mono text-xs text-tinta-3">camada em jogo: {cena.camada}</p>
      </Link>
    </motion.article>
  );
}
