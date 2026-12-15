import { expect, test } from "@playwright/test";

/**
 * Phase 3B end-to-end checks (production preview build).
 *
 * The preview bundle boots unauthenticated (role preview exists only in dev
 * builds), so these verify that the Phase 3B route guards protect the new
 * documents and appointments sections by redirecting to sign-in.
 */
test.describe("phase 3B route protection", () => {
  test("redirects unauthenticated visits to /appointments", async ({ page }) => {
    await page.goto("/appointments");
    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeVisible();
  });

  test("redirects unauthenticated visits to /appointments/schedule", async ({ page }) => {
    await page.goto("/appointments/schedule");
    await expect(page).toHaveURL(/\/login$/);
  });

  test("redirects unauthenticated visits to /documents", async ({ page }) => {
    await page.goto("/documents");
    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeVisible();
  });

  test("redirects unauthenticated visits to /documents/:id", async ({ page }) => {
    await page.goto("/documents/1");
    await expect(page).toHaveURL(/\/login$/);
  });
});
