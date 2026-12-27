import { expect, test } from "./apoio";

test.describe("métricas", () => {
  test("o resumo mostra 33% com as regras e 0% com o gateway completo", async ({
    page,
  }) => {
    await page.goto("/metricas");

    await expect(
      page.getByRole("heading", { name: "O que a suíte mediu" }),
    ).toBeVisible();
    await expect(page.getByText("33%", { exact: true })).toBeVisible();
    await expect(page.getByText("0%", { exact: true })).toBeVisible();
  });
});
