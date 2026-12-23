import { RouterProvider, createMemoryRouter } from "react-router";
import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import userEvent from "@testing-library/user-event";
import { appRoutes } from "@/routes";
import { renderWithProviders } from "@/test/test-utils";
import type { SessionRole } from "@/types/roles";

function renderAt(path: string, authRole: SessionRole | null = "MANAGER") {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  return renderWithProviders(<RouterProvider router={router} />, { authRole });
}

describe("application routes", () => {
  it("redirects unauthenticated visitors to the sign-in form", async () => {
    renderAt("/", null);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
  });

  it("renders the overview page at the root path for an authenticated session", async () => {
    renderAt("/");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Overview" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("navigation", { name: "Primary" }),
    ).toBeInTheDocument();
  });

  it("renders the applicant applications page for planned sections", async () => {
    renderAt("/applications", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "My applications" }),
    ).toBeInTheDocument();
  });

  it("renders the not-found page for unmatched paths without requiring a session", async () => {
    renderAt("/definitely/not/a/route", null);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Page not found" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to overview" })).toHaveAttribute(
      "href",
      "/",
    );
  });

  it("keeps loading, empty, error, and success states reachable on the overview page", async () => {
    renderAt("/");
    await waitFor(() =>
      expect(
        screen.getByRole("heading", { name: "Backend connectivity" }),
      ).toBeInTheDocument(),
    );
  });

  it("uses the development role preview on the sign-in page to enter a dashboard", async () => {
    const user = userEvent.setup();
    renderAt("/login", null);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Cadastral Surveyor" }));

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Cadastral Surveyor dashboard",
      }),
    ).toBeInTheDocument();
  });
});
