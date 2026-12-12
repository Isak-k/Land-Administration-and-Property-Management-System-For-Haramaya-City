import { screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import {
  NAV_ITEMS,
  navItemsForRole,
} from "@/components/layout/nav-items";
import { Sidebar } from "@/components/layout/sidebar";
import { DASHBOARD_ROUTES, ROLE_CODES } from "@/types/roles";
import { renderWithProviders } from "@/test/test-utils";

function labelsFor(role: (typeof ROLE_CODES)[number]): string[] {
  return navItemsForRole(role).map((item) => item.label);
}

describe("role-aware navigation configuration", () => {
  it("always includes the shared overview, dashboard, and profile entries", () => {
    for (const role of ROLE_CODES) {
      const labels = labelsFor(role);
      expect(labels).toContain("Overview");
      expect(labels).toContain("Dashboard");
      expect(labels).toContain("Profile");
    }
  });

  it("hides staff-only sections from applicants", () => {
    const labels = labelsFor("APPLICANT");
    expect(labels).not.toContain("Survey tasks");
    expect(labels).not.toContain("Central submissions");
    expect(labels).not.toContain("Land parcels");
    expect(labels).not.toContain("Administration");
  });

  it("exposes survey tasks to managers and surveyors only", () => {
    expect(labelsFor("MANAGER")).toContain("Survey tasks");
    expect(labelsFor("CADASTRAL_SURVEYOR")).toContain("Survey tasks");
    expect(labelsFor("REGISTRATION_OFFICER")).not.toContain("Survey tasks");
    expect(labelsFor("ADMINISTRATOR")).not.toContain("Survey tasks");
  });

  it("restricts central submissions to managers and administration to administrators", () => {
    expect(labelsFor("MANAGER")).toContain("Central submissions");
    expect(labelsFor("MANAGER")).not.toContain("Administration");
    expect(labelsFor("ADMINISTRATOR")).toContain("Administration");
    expect(labelsFor("ADMINISTRATOR")).not.toContain("Central submissions");
  });

  it("keeps certificates visible to applicants, officers, and managers", () => {
    expect(labelsFor("APPLICANT")).toContain("Certificates");
    expect(labelsFor("REGISTRATION_OFFICER")).toContain("Certificates");
    expect(labelsFor("MANAGER")).toContain("Certificates");
    expect(labelsFor("CADASTRAL_SURVEYOR")).not.toContain("Certificates");
    expect(labelsFor("ADMINISTRATOR")).not.toContain("Certificates");
  });

  it("exposes every dashboard route in the navigation table destinations", () => {
    const destinations = NAV_ITEMS.map((item) => item.to);
    for (const role of ROLE_CODES) {
      expect(destinations).toContain(DASHBOARD_ROUTES[role].split("/").slice(0, 2).join("/"));
    }
  });

  it("returns no navigation for unauthenticated or unrecognized sessions", () => {
    expect(navItemsForRole(null)).toEqual([]);
    expect(navItemsForRole("UNKNOWN")).toEqual([]);
  });
});

describe("rendered sidebar", () => {
  it("shows role-appropriate links for a manager session", () => {
    renderWithProviders(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
      { authRole: "MANAGER" },
    );
    expect(screen.getByRole("navigation", { name: "Primary" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Central submissions" })).toHaveAttribute(
      "href",
      "/central-submissions",
    );
    expect(screen.queryByRole("link", { name: "Administration" })).toBeNull();
  });

  it("explains that navigation is unavailable without a recognized role", () => {
    renderWithProviders(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
      { authRole: null },
    );
    expect(screen.getByTestId("sidebar-empty")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Overview" })).toBeNull();
  });
});
