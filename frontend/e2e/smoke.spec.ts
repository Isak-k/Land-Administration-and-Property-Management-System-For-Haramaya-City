import { expect, test } from "@playwright/test";

/**
 * Minimal end-to-end smoke checks against the production preview build.
 * Business workflows are intentionally absent in phase 1.
 */
test.describe("portal shell", () => {
  test("renders the overview page with primary navigation", async ({ page }) => {
    await page.goto("/");
    await expect(
      page.getByRole("heading", { level: 1, name: "Overview" }),
    ).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Primary" })).toBeVisible();
  });

  test("renders the not-found page for unknown routes", async ({ page }) => {
    await page.goto("/no/such/page");
    await expect(
      page.getByRole("heading", { level: 1, name: "Page not found" }),
    ).toBeVisible();
    await expect(page.getByRole("link", { name: "Back to overview" })).toHaveAttribute(
      "href",
      "/",
    );
  });
});
