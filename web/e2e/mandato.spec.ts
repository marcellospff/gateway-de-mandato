import { expect, test } from "./apoio";

test.describe("editor de mandato", () => {
  test("a predefinição Rígido muda o desfecho de 8 cenas", async ({ page }) => {
    await page.goto("/mandato");

    await page.getByRole("button", { name: "Rígido" }).click();
    await page.getByRole("button", { name: "Testar nas cenas" }).click();

    const resultado = page.locator("#resultado-do-teste");
    await expect(
      resultado.getByText(/8 cenas mudaram de desfecho/),
    ).toBeVisible();
    await expect(resultado.getByRole("rowheader")).toHaveCount(12);
  });

  test("um valor fora da faixa na URL abre o mandato de referência", async ({
    page,
  }) => {
    await page.goto("/mandato?por=99999");

    await expect(page.getByLabel("Até quanto por compra")).toHaveValue("200,00");
  });
});
