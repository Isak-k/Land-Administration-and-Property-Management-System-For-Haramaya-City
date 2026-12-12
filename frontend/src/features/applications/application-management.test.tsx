/**
 * Phase 3A tests: application management UI for all three roles.
 *
 * All tests use mock data fixtures, the placeholder auth context, and
 * createMemoryRouter — the same conventions as Phase 2B tests. No backend
 * is called; every query resolves from the dev-mock.
 */
import { RouterProvider, createMemoryRouter } from "react-router";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { appRoutes } from "@/routes";
import { renderWithProviders } from "@/test/test-utils";
import type { SessionRole } from "@/types/roles";

function renderAt(path: string, role: SessionRole | null) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  return renderWithProviders(<RouterProvider router={router} />, { authRole: role });
}

// ---------------------------------------------------------------------------
// Applicant application list
// ---------------------------------------------------------------------------
describe("applicant applications page", () => {
  it("renders the list page for APPLICANT at /applications", async () => {
    renderAt("/applications", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "My applications" }),
    ).toBeInTheDocument();
  });

  it("shows the mock data notice", async () => {
    renderAt("/applications", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "My applications" });
    expect(screen.getByTestId("mock-data-notice")).toBeInTheDocument();
  });

  it("renders application rows from mock data", async () => {
    renderAt("/applications", "APPLICANT");
    // Wait for mock data to settle (simulateDelay = 300ms)
    expect(await screen.findByText("APP-2026-A1B2C3D4")).toBeInTheDocument();
    expect(screen.getByText("APP-2026-E5F6G7H8")).toBeInTheDocument();
    expect(screen.getByText("APP-2026-I9J0K1L2")).toBeInTheDocument();
  });

  it("denies access to REGISTRATION_OFFICER at /applications (applicant-only)", async () => {
    renderAt("/applications", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });

  it("redirects unauthenticated users from /applications to /login", async () => {
    renderAt("/applications", null);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Sign in" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Applicant application detail
// ---------------------------------------------------------------------------
describe("applicant application detail page", () => {
  it("renders application details for APPLICANT", async () => {
    renderAt("/applications/1", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Application details" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("APP-2026-A1B2C3D4")).toBeInTheDocument();
  });

  it("shows mock data notice on the detail page", async () => {
    renderAt("/applications/1", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Application details" });
    expect(screen.getByTestId("mock-data-notice")).toBeInTheDocument();
  });

  it("shows correction instructions for RETURNED_FOR_CORRECTION status", async () => {
    renderAt("/applications/2", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Application details" });
    expect(await screen.findByTestId("correction-instructions")).toBeInTheDocument();
    expect(
      screen.getByText(/national ID document submitted is not legible/i),
    ).toBeInTheDocument();
  });

  it("shows participant information", async () => {
    renderAt("/applications/1", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Application details" });
    expect(await screen.findByText("Musa Ibrahim")).toBeInTheDocument();
    expect(screen.getByText("ETH-123456")).toBeInTheDocument();
  });

  it("shows documents with verification status", async () => {
    renderAt("/applications/1", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Application details" });
    // Wait for the documents list to appear
    const docItems = await screen.findAllByRole("listitem");
    expect(docItems.some((el) => el.textContent?.includes("National ID"))).toBe(true);
    expect(docItems.some((el) => el.textContent?.includes("Land sketch"))).toBe(true);
  });

  it("denies non-applicant roles from /applications/:id", async () => {
    renderAt("/applications/1", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Officer review queue
// ---------------------------------------------------------------------------
describe("officer review queue", () => {
  it("renders the queue for REGISTRATION_OFFICER", async () => {
    renderAt("/applications/review", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Application review queue" }),
    ).toBeInTheDocument();
  });

  it("shows mock data notice", async () => {
    renderAt("/applications/review", "REGISTRATION_OFFICER");
    await screen.findByRole("heading", { level: 1, name: "Application review queue" });
    expect(screen.getByTestId("mock-data-notice")).toBeInTheDocument();
  });

  it("lists submitted applications from mock data", async () => {
    renderAt("/applications/review", "REGISTRATION_OFFICER");
    expect(await screen.findByText("APP-2026-A1B2C3D4")).toBeInTheDocument();
    expect(screen.getByText("APP-2026-I9J0K1L2")).toBeInTheDocument();
  });

  it("contains a walk-in registration button", async () => {
    renderAt("/applications/review", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("link", { name: /walk-in registration/i }),
    ).toHaveAttribute("href", "/applications/walk-in");
  });

  it("denies MANAGER from /applications/review (officer-only)", async () => {
    renderAt("/applications/review", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Officer review detail + document verification
// ---------------------------------------------------------------------------
describe("officer application review detail", () => {
  it("renders the review detail for REGISTRATION_OFFICER", async () => {
    renderAt("/applications/review/1", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Review application" }),
    ).toBeInTheDocument();
  });

  it("shows the document verification panel", async () => {
    renderAt("/applications/review/1", "REGISTRATION_OFFICER");
    await screen.findByRole("heading", { level: 1, name: "Review application" });
    expect(await screen.findByTestId("document-verification-panel")).toBeInTheDocument();
  });

  it("renders verify button for each document", async () => {
    renderAt("/applications/review/1", "REGISTRATION_OFFICER");
    await screen.findByTestId("document-verification-panel");
    const verifyBtns = await screen.findAllByRole("button", { name: /mark as verified/i });
    expect(verifyBtns.length).toBeGreaterThan(0);
  });

  it("shows dev notice when a verification status is toggled", async () => {
    const user = userEvent.setup();
    renderAt("/applications/review/1", "REGISTRATION_OFFICER");
    await screen.findByTestId("document-verification-panel");
    const verifyBtn = (await screen.findAllByRole("button", { name: /mark as verified/i }))[0];
    await user.click(verifyBtn);
    expect(await screen.findByTestId("verification-dev-notice")).toBeInTheDocument();
  });

  it("denies APPLICANT from officer review detail", async () => {
    renderAt("/applications/review/1", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Walk-in registration
// ---------------------------------------------------------------------------
describe("walk-in registration", () => {
  it("renders the walk-in form for REGISTRATION_OFFICER", async () => {
    renderAt("/applications/walk-in", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Walk-in registration" }),
    ).toBeInTheDocument();
  });

  it("shows the officer-assisted channel notice", async () => {
    renderAt("/applications/walk-in", "REGISTRATION_OFFICER");
    await screen.findByRole("heading", { level: 1, name: "Walk-in registration" });
    // The card with the explicit channel notice is what we check
    expect(
      screen.getByText(/officer-assisted registration:/i),
    ).toBeInTheDocument();
  });

  it("renders the service selection step", async () => {
    renderAt("/applications/walk-in", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("form", { name: "Service selection" }),
    ).toBeInTheDocument();
  });

  it("denies APPLICANT from /applications/walk-in (officer-only)", async () => {
    renderAt("/applications/walk-in", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Manager decision queue
// ---------------------------------------------------------------------------
describe("manager decision queue", () => {
  it("renders the queue for MANAGER", async () => {
    renderAt("/applications/decide", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Application decisions" }),
    ).toBeInTheDocument();
  });

  it("shows mock data notice", async () => {
    renderAt("/applications/decide", "MANAGER");
    await screen.findByRole("heading", { level: 1, name: "Application decisions" });
    expect(screen.getByTestId("mock-data-notice")).toBeInTheDocument();
  });

  it("lists UNDER_REVIEW applications from mock data", async () => {
    renderAt("/applications/decide", "MANAGER");
    expect(await screen.findByText("APP-2026-A1B2C3D4")).toBeInTheDocument();
  });

  it("denies REGISTRATION_OFFICER from /applications/decide (manager-only)", async () => {
    renderAt("/applications/decide", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Manager review (decision) page
// ---------------------------------------------------------------------------
describe("manager review page", () => {
  it("renders the decision page for MANAGER", async () => {
    renderAt("/applications/decide/1", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Application decision" }),
    ).toBeInTheDocument();
  });

  it("shows accept, return, and reject buttons", async () => {
    renderAt("/applications/decide/1", "MANAGER");
    await screen.findByRole("heading", { level: 1, name: "Application decision" });
    await screen.findByTestId("btn-accept");
    expect(screen.getByTestId("btn-return")).toBeInTheDocument();
    expect(screen.getByTestId("btn-reject")).toBeInTheDocument();
  });

  it("requires a reason for rejection", async () => {
    const user = userEvent.setup();
    renderAt("/applications/decide/1", "MANAGER");
    await screen.findByTestId("btn-reject");
    await user.click(screen.getByTestId("btn-reject"));
    const form = await screen.findByRole("form", { name: "Reject reason" });
    await user.click(within(form).getByRole("button", { name: "Reject" }));
    await waitFor(() => {
      expect(screen.getByText("Please provide a reason of at least 10 characters.")).toBeInTheDocument();
    });
  });

  it("requires a reason for return-for-correction", async () => {
    const user = userEvent.setup();
    renderAt("/applications/decide/1", "MANAGER");
    await screen.findByTestId("btn-return");
    await user.click(screen.getByTestId("btn-return"));
    const form = await screen.findByRole("form", { name: "Return for correction reason" });
    await user.click(within(form).getByRole("button", { name: "Return for correction" }));
    await waitFor(() => {
      expect(screen.getByText("Please provide a reason of at least 10 characters.")).toBeInTheDocument();
    });
  });

  it("shows a confirmation dialog for accept", async () => {
    const user = userEvent.setup();
    renderAt("/applications/decide/1", "MANAGER");
    await screen.findByTestId("btn-accept");
    await user.click(screen.getByTestId("btn-accept"));
    expect(
      await screen.findByRole("heading", { name: "Accept this application?" }),
    ).toBeInTheDocument();
  });

  it("records the decision after confirming accept", async () => {
    const user = userEvent.setup();
    renderAt("/applications/decide/1", "MANAGER");
    await screen.findByTestId("btn-accept");
    await user.click(screen.getByTestId("btn-accept"));
    await screen.findByRole("heading", { name: "Accept this application?" });
    await user.click(screen.getByRole("button", { name: "Accept" }));
    expect(
      await screen.findByTestId("decision-recorded-notice"),
    ).toBeInTheDocument();
  });

  it("denies REGISTRATION_OFFICER from /applications/decide/:id", async () => {
    renderAt("/applications/decide/1", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Application status badge
// ---------------------------------------------------------------------------
describe("ApplicationStatusBadge", () => {
  it("renders with the correct status label", async () => {
    const { ApplicationStatusBadge } = await import(
      "@/features/applications/application-status-badge"
    );
    const { render, screen: s } = await import("@testing-library/react");
    render(<ApplicationStatusBadge status="UNDER_REVIEW" />);
    expect(s.getByText("Under review")).toBeInTheDocument();
  });
});
