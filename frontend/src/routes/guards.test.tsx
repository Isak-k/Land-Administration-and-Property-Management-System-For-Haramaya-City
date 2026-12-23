import { RouterProvider, createMemoryRouter } from "react-router";
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { appRoutes } from "@/routes";
import { renderWithProviders } from "@/test/test-utils";
import type { SessionRole } from "@/types/roles";

function renderAt(path: string, authRole: SessionRole | null) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  return renderWithProviders(<RouterProvider router={router} />, { authRole });
}

describe("protected routing", () => {
  it("rejects unauthenticated access to a protected dashboard route", async () => {
    renderAt("/dashboard/manager", null);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeInTheDocument();
  });

  it("rejects unauthenticated access to role-restricted sections", async () => {
    renderAt("/administration", null);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeInTheDocument();
  });
});

describe("role-based route guards", () => {
  it("renders the manager dashboard for a manager session", async () => {
    renderAt("/dashboard/manager", "MANAGER");
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Manager dashboard",
      }),
    ).toBeInTheDocument();
  });

  it("shows the access-denied page for a role that does not own the route", async () => {
    renderAt("/dashboard/manager", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/this section is available to: Manager/)).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Return to your dashboard" }),
    ).toBeInTheDocument();
  });

  it("denies administrator-only sections to other roles", async () => {
    renderAt("/administration", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });

  it("routes each session to its own dashboard from the dashboard index", async () => {
    renderAt("/dashboard", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Registration Officer dashboard",
      }),
    ).toBeInTheDocument();
  });

  it("shows access-denied for a session whose role the frontend does not recognize", async () => {
    renderAt("/dashboard", "UNKNOWN");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Signed-in role: Unrecognized role/)).toBeInTheDocument();
  });
});

describe("session initialization", () => {
  it("shows a loading state instead of redirecting while the session resolves", () => {
    const router = createMemoryRouter(appRoutes, {
      initialEntries: ["/dashboard/manager"],
    });
    renderWithProviders(<RouterProvider router={router} />, {
      initialSession: { status: "loading", user: null, role: null },
    });

    expect(screen.getByText("Checking your session…")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 1, name: "Sign in" })).toBeNull();
    expect(
      screen.queryByRole("heading", { level: 1, name: "Manager dashboard" }),
    ).toBeNull();
  });
});
