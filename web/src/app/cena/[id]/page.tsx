import type { Metadata } from "next";

import { Tocador } from "@/componentes/cena/Tocador";

export const metadata: Metadata = { title: "Cena guiada" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Tocador id={id} />;
}
