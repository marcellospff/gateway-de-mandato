import { expect, test } from "./apoio";

test.describe("página inicial", () => {
  test("mostra o título e os links para as cinco telas", async ({ page }) => {
    await page.goto("/");

    await expect(page).toHaveTitle(/Gateway de Mandato/);
    await expect(
      page.getByRole("heading", { level: 1, name: /O agente pede/ }),
    ).toBeVisible();

    const secoes = page.getByRole("navigation", { name: "Seções" });
    for (const rotulo of [
      "Cena guiada",
      "Laboratório",
      "Mandato",
      "Trilha",
      "Métricas",
    ]) {
      await expect(secoes.getByRole("link", { name: rotulo })).toBeVisible();
    }
  });
});
