import { expect, test } from "./apoio";

test.describe("cena guiada", () => {
  test("lista as 12 cenas", async ({ page }) => {
    await page.goto("/cena");

    await expect(
      page.getByRole("heading", { level: 1, name: "Cena guiada" }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: /camada em jogo/i }),
    ).toHaveCount(12);
  });

  test("toca a cena até o resumo final", async ({ page }) => {
    await page.goto("/cena/golpe-na-avaliacao");

    const proximo = page.getByRole("button", { name: "Próximo" });
    await expect(proximo).toBeVisible();
    for (let i = 0; i < 30 && (await proximo.isEnabled()); i += 1) {
      await proximo.click();
    }

    await expect(
      page.getByRole("heading", { name: "Como a história termina" }),
    ).toBeVisible();
    await expect(page.getByText("A lição da cena")).toBeVisible();
  });
});
