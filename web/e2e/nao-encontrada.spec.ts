import { expect, test } from "./apoio";

test.describe("rota inexistente", () => {
  test("mostra a página 404 do site", async ({ page }) => {
    const resposta = await page.goto("/uma-rota-que-nao-existe");

    expect(resposta?.status()).toBe(404);
    await expect(
      page.getByRole("heading", { level: 1, name: "Essa página não existe." }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Voltar ao início" }),
    ).toBeVisible();
  });
});
