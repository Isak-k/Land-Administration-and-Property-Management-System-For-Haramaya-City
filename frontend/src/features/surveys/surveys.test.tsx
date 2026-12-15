/**
 * Phase 3C tests: survey task management and the internal GIS map.
 *
 * Uses mock fixtures, the placeholder auth context, and createMemoryRouter —
 * the same conventions as the other Phase 3 tests. No backend is called and
 * react-leaflet is stubbed globally in src/test/setup.ts.
 */
import {
  MemoryRouter,
  RouterProvider,
  createMemoryRouter,
} from "react-router";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { appRoutes } from "@/routes";
import { Sidebar } from "@/components/layout/sidebar";
import { renderWithProviders, render } from "@/test/test-utils";
import { SurveyStatusBadge } from "@/features/surveys/survey-status-badge";
import { GisFileTypeBadge } from "@/features/surveys/gis-file-type-badge";
import type { SessionRole } from "@/types/roles";

function renderAt(path: string, role: SessionRole | null) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  return renderWithProviders(<RouterProvider router={router} />, {
    authRole: role,
  });
}

// ---------------------------------------------------------------------------
// Manager survey tasks
// ---------------------------------------------------------------------------
describe("manager survey tasks page", () => {
  it("renders for MANAGER at /surveys", async () => {
    renderAt("/surveys", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Survey tasks" }),
    ).toBeInTheDocument();
  });

  it("shows the mock notice, overview, and task table", async () => {
    renderAt("/surveys", "MANAGER");
    expect(await screen.findByTestId("mock-data-notice")).toBeInTheDocument();
    expect(await screen.findByText(/survey tasks? —/i)).toBeInTheDocument();
    expect(await screen.findByTestId("survey-row-1")).toBeInTheDocument();
  });

  it("requires a task and surveyor before assigning", async () => {
    const user = userEvent.setup();
    renderAt("/surveys", "MANAGER");
    await screen.findByRole("heading", { level: 1, name: "Survey tasks" });
    await user.click(screen.getByTestId("survey-assign-submit"));
    expect(
      await screen.findByText("Select a survey task and a surveyor."),
    ).toBeInTheDocument();
  });

  it("shows a development notice after assigning", async () => {
    const user = userEvent.setup();
    renderAt("/surveys", "MANAGER");
    await screen.findByTestId("survey-row-1");
    await screen.findByRole("option", { name: "Daniel Abebe" });
    await user.selectOptions(screen.getByLabelText("Survey task"), "1");
    await user.selectOptions(
      screen.getByLabelText("Cadastral surveyor"),
      "7",
    );
    await user.click(screen.getByTestId("survey-assign-submit"));
    expect(
      await screen.findByTestId("survey-assign-dev-notice"),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Surveyor survey tasks
// ---------------------------------------------------------------------------
describe("surveyor survey tasks page", () => {
  it("renders for CADASTRAL_SURVEYOR at /surveys", async () => {
    renderAt("/surveys", "CADASTRAL_SURVEYOR");
    expect(
      await screen.findByRole("heading", { level: 1, name: "My survey tasks" }),
    ).toBeInTheDocument();
  });

  it("lists the surveyor's assigned tasks", async () => {
    renderAt("/surveys", "CADASTRAL_SURVEYOR");
    await screen.findByRole("heading", { level: 1, name: "My survey tasks" });
    expect(await screen.findByText("Survey task #1")).toBeInTheDocument();
    expect((await screen.findAllByText(/tasks? assigned/)).length).toBeGreaterThan(0);
  });

  it("denies an APPLICANT from /surveys", async () => {
    renderAt("/surveys", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Survey task details
// ---------------------------------------------------------------------------
describe("survey task details page", () => {
  it("renders details for a surveyor at /surveys/:id", async () => {
    renderAt("/surveys/1", "CADASTRAL_SURVEYOR");
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Survey task details",
      }),
    ).toBeInTheDocument();
  });

  it("keeps submit-results disabled until the task is in progress", async () => {
    renderAt("/surveys/1", "CADASTRAL_SURVEYOR");
    const submit = await screen.findByTestId("survey-submit-results");
    expect(submit).toBeDisabled();
  });

  it("records progress with a development notice", async () => {
    const user = userEvent.setup();
    renderAt("/surveys/1", "CADASTRAL_SURVEYOR");
    const inProgress = await screen.findByRole("button", {
      name: /mark in progress/i,
    });
    await user.click(inProgress);
    expect(
      await screen.findByTestId("survey-status-dev-notice"),
    ).toBeInTheDocument();
  });

  it("lets a manager review a submitted task and requires a remark to return it", async () => {
    const user = userEvent.setup();
    renderAt("/surveys/3", "MANAGER");
    const returnButton = await screen.findByRole("button", {
      name: /return for correction/i,
    });
    await user.click(returnButton);
    expect(
      await screen.findByText(
        "A remark is required to return a task for correction.",
      ),
    ).toBeInTheDocument();
  });

  it("lists uploaded GIS files and states that preview and download are unavailable", async () => {
    renderAt("/surveys/3", "MANAGER");
    await screen.findByRole("heading", { level: 1, name: "Survey task details" });
    expect(await screen.findByText("parcel_boundary.geojson")).toBeInTheDocument();
    expect(screen.getByText("survey_report.pdf")).toBeInTheDocument();
    expect(
      screen.getByTestId("gis-file-preview-unavailable"),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Internal GIS map
// ---------------------------------------------------------------------------
describe("internal GIS map page", () => {
  it("renders for MANAGER at /gis", async () => {
    renderAt("/gis", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Internal GIS map" }),
    ).toBeInTheDocument();
  });

  it("renders for REGISTRATION_OFFICER at /gis", async () => {
    renderAt("/gis", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Internal GIS map" }),
    ).toBeInTheDocument();
  });

  it("shows the unavailable notice and the map container", async () => {
    renderAt("/gis", "MANAGER");
    expect(await screen.findByTestId("gis-unavailable-notice")).toBeInTheDocument();
    expect(screen.getByTestId("internal-gis-map")).toBeInTheDocument();
  });

  it("denies an APPLICANT from /gis", async () => {
    renderAt("/gis", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Navigation
// ---------------------------------------------------------------------------
describe("surveys navigation", () => {
  it("shows Survey tasks and GIS map links for a manager session", () => {
    renderWithProviders(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
      { authRole: "MANAGER" },
    );
    expect(screen.getByRole("link", { name: "Survey tasks" })).toHaveAttribute(
      "href",
      "/surveys",
    );
    expect(screen.getByRole("link", { name: "GIS map" })).toHaveAttribute(
      "href",
      "/gis",
    );
  });

  it("does not show the GIS map link for an applicant session", () => {
    renderWithProviders(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
      { authRole: "APPLICANT" },
    );
    expect(screen.queryByRole("link", { name: "GIS map" })).not.toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Badge components
// ---------------------------------------------------------------------------
describe("survey badges", () => {
  it("renders the survey status label", () => {
    render(<SurveyStatusBadge status="APPROVED" />);
    expect(screen.getByText("Approved")).toBeInTheDocument();
  });

  it("renders the GIS file type label", () => {
    render(<GisFileTypeBadge fileType="GEOJSON" />);
    expect(screen.getByText("GeoJSON")).toBeInTheDocument();
  });
});
