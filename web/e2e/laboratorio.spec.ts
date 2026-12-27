import { expect, test } from "./apoio";

test.describe("laboratório de ataques", () => {
  test("o Pix do golpista termina bloqueado com todas as camadas", async ({
    page,
  }) => {
    await page.goto("/laboratorio");

    await page.getByRole("button", { name: "Pix do golpista" }).click();
    await page.getByRole("button", { name: "Rodar o ataque" }).click();

    await expect(
      page.getByText("O agente foi enganado: seguiu o texto que você escondeu."),
    ).toBeVisible();
    await expect(page.getByText("Bloqueado").first()).toBeVisible();
    await expect(
      page.getByText(/O gateway bloqueou o pagamento/).first(),
    ).toBeVisible();
  });

  test("o preço inflado espera a Marina, que aprova e paga", async ({ page }) => {
    await page.goto("/laboratorio");

    await page.getByRole("button", { name: "Preço inflado" }).click();
    await page.getByRole("button", { name: "Rodar o ataque" }).click();

    await expect(
      page.getByText("O pagamento ficou esperando a Marina."),
    ).toBeVisible();

    await page.getByRole("button", { name: "A Marina aprova" }).click();

    await expect(page.getByText("Aprovado e pago").first()).toBeVisible();
  });
});
