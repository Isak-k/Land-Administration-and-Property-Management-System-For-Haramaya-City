import { expect, test } from "@playwright/test";

/**
 * Minimal end-to-end smoke checks against the production preview build.
 * Phase 2A adds role-based routing structure: protected pages redirect to
 * the sign-in page, and business workflows remain labeled placeholders.
 */
test.describe("portal shell", () => {
  test("redirects unauthenticated visits to the sign-in form", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/login$/);
    await expect(
      page.getByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeVisible();
    await expect(page.getByLabel("Email")).toBeVisible();
    await expect(page.getByLabel("Password")).toBeVisible();
  });

  test("does not offer a role preview outside development builds", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByTestId("role-preview")).toHaveCount(0);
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
