/** O apoio de todo teste de ponta a ponta: a API de verdade atrás do /api e a
 * auditoria que roda sozinha ao fim de cada teste.
 *
 * Em produção o site não tem rewrite de /api (quem une site e API é a Vercel).
 * Aqui quem faz esse papel é o teste: cada chamada a /api/** é encaminhada para
 * a API real em 127.0.0.1:8000, trocando só a origem. */

import { expect, test as base, type Route } from "@playwright/test";

export const ORIGEM_DA_API = "http://127.0.0.1:8000";

declare global {
  interface Window {
    __violacoesDeCsp?: string[];
  }
}

async function encaminharParaApi(route: Route) {
  const url = new URL(route.request().url());
  try {
    const resposta = await route.fetch({
      url: `${ORIGEM_DA_API}${url.pathname}${url.search}`,
    });
    await route.fulfill({ response: resposta });
  } catch {
    // A página desistiu do pedido no meio do caminho (navegação ou re-render).
    await route.abort().catch(() => {});
  }
}

/** O que toda página prova, sem exceção: nada de rolagem lateral, de erro no
 * console, de exceção solta nem de violação da CSP. A fixture é automática:
 * registra os ouvintes antes do teste e confere tudo quando ele termina. */
export const test = base.extend<{ auditoria: void }>({
  auditoria: [
    async ({ page }, use) => {
      const errosDoConsole: { texto: string; url: string }[] = [];
      const errosDaPagina: string[] = [];
      page.on("console", (mensagem) => {
        if (mensagem.type() === "error") {
          errosDoConsole.push({
            texto: mensagem.text(),
            url: mensagem.location().url,
          });
        }
      });
      page.on("pageerror", (erro) => errosDaPagina.push(String(erro)));
      await page.addInitScript(() => {
        window.__violacoesDeCsp = [];
        document.addEventListener("securitypolicyviolation", (evento) => {
          window.__violacoesDeCsp?.push(
            `${evento.violatedDirective}: ${evento.blockedURI}`,
          );
        });
      });
      await page.route("**/api/**", encaminharParaApi);

      await use();

      const medidas = await page.evaluate(() => ({
        conteudo: document.documentElement.scrollWidth,
        janela: window.innerWidth,
      }));
      const violacoes = await page.evaluate(() => window.__violacoesDeCsp ?? []);
      // O navegador registra como erro do console quando o próprio documento
      // responde 404; é ruído dele, não do site (o teste da rota inexistente).
      const errosReais = errosDoConsole
        .filter(
          (erro) =>
            !(
              erro.texto.startsWith("Failed to load resource") &&
              erro.url === page.url()
            ),
        )
        .map((erro) => erro.texto);
      expect
        .soft(
          medidas.conteudo,
          `rolagem lateral: scrollWidth ${medidas.conteudo} > innerWidth ${medidas.janela}`,
        )
        .toBeLessThanOrEqual(medidas.janela);
      expect.soft(errosReais, "erros no console do navegador").toEqual([]);
      expect.soft(errosDaPagina, "exceções soltas na página").toEqual([]);
      expect.soft(violacoes, "violações da CSP").toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };
