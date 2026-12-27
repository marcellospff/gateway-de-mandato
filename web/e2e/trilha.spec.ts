import { expect, test } from "./apoio";

test.describe("trilha de auditoria", () => {
  test("verifica a trilha e aponta o elo quebrado depois da adulteração", async ({
    page,
  }) => {
    await page.goto("/trilha?cena=golpe-na-avaliacao");

    await expect(page.getByText("Trilha íntegra")).toBeVisible();
    await expect(page.getByText(/eventos conferidos/)).toBeVisible();

    await page.getByRole("button", { name: "Adulterar a trilha" }).click();
    await page
      .getByRole("button", { name: "Mudar a hora no evento 1", exact: true })
      .click();

    await expect(page.getByText("Adulteração encontrada")).toBeVisible();
    await expect(page.getByText(/elo quebrado/)).toBeVisible();
  });
});
