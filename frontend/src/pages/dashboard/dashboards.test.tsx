import { RouterProvider, createMemoryRouter } from "react-router";
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { appRoutes } from "@/routes";
import { renderWithProviders } from "@/test/test-utils";
import { DASHBOARD_ROUTES, ROLE_CODES, ROLE_LABELS } from "@/types/roles";

function renderDashboardFor(role: (typeof ROLE_CODES)[number]) {
  const router = createMemoryRouter(appRoutes, {
    initialEntries: [DASHBOARD_ROUTES[role]],
  });
  return renderWithProviders(<RouterProvider router={router} />, { authRole: role });
}

const DISTINCTIVE_ENTRY: Record<(typeof ROLE_CODES)[number], string> = {
  APPLICANT: "My applications",
  REGISTRATION_OFFICER: "Application review queue",
  MANAGER: "Central submissions",
  CADASTRAL_SURVEYOR: "Assigned survey tasks",
  ADMINISTRATOR: "Employee accounts",
};

describe("role dashboards", () => {
  it.each([...ROLE_CODES])("renders the %s dashboard for its own role", (role) => {
    renderDashboardFor(role);

    expect(
      screen.getByRole("heading", {
        level: 1,
        name: `${ROLE_LABELS[role]} dashboard`,
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 3, name: DISTINCTIVE_ENTRY[role] }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Open" }).length).toBeGreaterThan(0);
  });

  it.each([...ROLE_CODES])(
    "labels every %s dashboard as showing no live records",
    (role) => {
      renderDashboardFor(role);
      expect(screen.getByTestId("dashboard-data-notice")).toBeInTheDocument();
      expect(
        screen.getByText(/Nothing on this page represents real system data/),
      ).toBeInTheDocument();
    },
  );

  it("keeps applicants away from internal GIS and staff workflows in structure", () => {
    renderDashboardFor("APPLICANT");
    const links = screen
      .getAllByRole("link", { name: "Open" })
      .map((link) => link.getAttribute("href"));
    expect(links).not.toContain("/surveys");
    expect(links).not.toContain("/central-submissions");
    expect(links).not.toContain("/administration");
    expect(links).not.toContain("/parcels");
  });

  it("keeps legal approval entry points on the manager dashboard only", () => {
    renderDashboardFor("ADMINISTRATOR");
    const administratorText = document.body.textContent ?? "";
    expect(administratorText).toContain("no legal approval actions");
    expect(screen.queryByRole("heading", { level: 3, name: "Central submissions" })).toBeNull();
  });
});
