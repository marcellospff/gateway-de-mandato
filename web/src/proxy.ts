/** Política de segurança de conteúdo (CSP) com nonce, gerada a cada requisição.
 *
 * Só roda o JavaScript que o próprio site entrega: cada página recebe um número
 * aleatório (nonce) e o navegador recusa qualquer script sem ele. Assim, mesmo que um
 * texto do visitante chegasse à página como HTML, um <script> dentro dele não rodaria.
 *
 * Estilos: as folhas de estilo são do próprio site; atributos style="..." (usados pelas
 * animações) são permitidos, porque não executam código.
 */

import { type NextRequest, NextResponse } from "next/server";

export function politicaDeConteudo(nonce: string, desenvolvimento: boolean): string {
  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${desenvolvimento ? " 'unsafe-eval'" : ""}`,
    // Em desenvolvimento, o Next injeta estilos sem nonce; e, havendo nonce na regra, o
    // navegador ignora 'unsafe-inline'. Por isso o nonce só entra em produção.
    desenvolvimento ? "style-src 'self' 'unsafe-inline'" : `style-src 'self' 'nonce-${nonce}'`,
    "style-src-attr 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "upgrade-insecure-requests",
  ].join("; ");
}

export function proxy(request: NextRequest) {
  const nonce = btoa(crypto.randomUUID());
  const csp = politicaDeConteudo(nonce, process.env.NODE_ENV === "development");

  const cabecalhos = new Headers(request.headers);
  cabecalhos.set("x-nonce", nonce);
  cabecalhos.set("Content-Security-Policy", csp);

  const resposta = NextResponse.next({ request: { headers: cabecalhos } });
  resposta.headers.set("Content-Security-Policy", csp);
  resposta.headers.set("X-Content-Type-Options", "nosniff");
  resposta.headers.set("X-Frame-Options", "DENY");
  resposta.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  resposta.headers.set("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
  resposta.headers.set("Cross-Origin-Opener-Policy", "same-origin");
  return resposta;
}

export const config = {
  matcher: [
    {
      source: "/((?!api|_next/static|_next/image|favicon.ico|icon.svg).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
