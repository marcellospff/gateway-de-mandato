import { fileURLToPath } from "node:url";

import { defineConfig, devices } from "@playwright/test";

import { ORIGEM_DA_API } from "./e2e/apoio";

/** A raiz do repositório, de onde `uv` encontra o projeto Python da API. */
const RAIZ = fileURLToPath(new URL("..", import.meta.url));

const PORTA_DO_SITE = 3000;
const ORIGEM_DO_SITE = `http://127.0.0.1:${PORTA_DO_SITE}`;

/** Em produção o rewrite de /api não existe: quem encaminha as chamadas para a
 * API é o próprio teste, via page.route (veja e2e/apoio.ts). Por isso os dois
 * servidores sobem aqui: o site como vai para o ar (next build + next start,
 * com a CSP de produção) e a API de verdade. */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : undefined,
  reporter: process.env.CI ? "blob" : "list",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  use: {
    baseURL: ORIGEM_DO_SITE,
    trace: "off",
    video: "off",
    screenshot: "off",
  },
  projects: [
    {
      name: "largo",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } },
    },
    {
      name: "estreito",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 390, height: 844 },
      },
    },
  ],
  webServer: [
    {
      command: `uv run uvicorn servidor.main:app --port ${new URL(ORIGEM_DA_API).port}`,
      url: `${ORIGEM_DA_API}/api/demo/cenas`,
      cwd: RAIZ,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: `npm run start -- -p ${PORTA_DO_SITE}`,
      url: ORIGEM_DO_SITE,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
});
