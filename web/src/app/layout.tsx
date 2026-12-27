import "@fontsource-variable/fraunces/wght.css";
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./globals.css";

import type { Metadata, Viewport } from "next";
import { headers } from "next/headers";
import type { ReactNode } from "react";

import { Navegacao } from "@/componentes/Navegacao";
import { Rodape } from "@/componentes/Rodape";

export const metadata: Metadata = {
  title: {
    default: "Gateway de Mandato",
    template: "%s · Gateway de Mandato",
  },
  description:
    "Um porteiro para pagamentos feitos por agentes de IA: mandato assinado, proveniência, detector de injeção e trilha à prova de adulteração, num simulador de Pix.",
  robots: { index: true, follow: true },
  // A imagem vem de app/opengraph-image.png; na Vercel, o Next completa o endereço
  // absoluto com o domínio de produção.
  openGraph: {
    type: "website",
    locale: "pt_BR",
    siteName: "Gateway de Mandato",
    title: "Gateway de Mandato",
    description:
      "O agente pede, o gateway confere: mandato assinado, proveniência e trilha auditável para pagamentos feitos por agentes de IA, num simulador de Pix.",
  },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = {
  themeColor: "#F4F1EA",
  colorScheme: "light",
};

export default async function Layout({ children }: { children: ReactNode }) {
  // Ler o cabeçalho torna cada página dinâmica, o que o nonce da CSP exige: o Next
  // aplica o mesmo nonce aos próprios scripts.
  await headers();
  return (
    <html lang="pt-BR">
      <body className="flex min-h-dvh flex-col antialiased">
        <a
          href="#conteudo"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:bg-tinta focus:px-3 focus:py-2 focus:text-recibo"
        >
          Pular para o conteúdo
        </a>
        <Navegacao />
        <main id="conteudo" className="flex-1">
          {children}
        </main>
        <Rodape />
      </body>
    </html>
  );
}
