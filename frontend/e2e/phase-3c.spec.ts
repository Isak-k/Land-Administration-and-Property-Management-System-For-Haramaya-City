import { expect, test } from "@playwright/test";

/**
 * Phase 3C end-to-end checks (production preview build).
 *
 * The preview bundle boots unauthenticated (role preview exists only in dev
 * builds), so these verify that the Phase 3C route guards protect the survey
 * and internal GIS sections by redirecting to sign-in.
 */
test.describe("phase 3C route protection", () => {
  test("redirects unauthenticated visits to /surveys", async ({ page }) => {
    await page.goto("/surveys");
    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeVisible();
  });

  test("redirects unauthenticated visits to /surveys/:id", async ({ page }) => {
    await page.goto("/surveys/1");
    await expect(page).toHaveURL(/\/login$/);
  });

  test("redirects unauthenticated visits to /gis", async ({ page }) => {
    await page.goto("/gis");
    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeVisible();
  });
});
