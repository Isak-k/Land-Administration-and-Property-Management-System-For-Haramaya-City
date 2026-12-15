/**
 * Phase 3B tests: document management UI for all three roles.
 *
 * Uses mock fixtures, the placeholder auth context, and createMemoryRouter —
 * the same conventions as the other Phase 3 tests. No backend is called.
 */
import {
  MemoryRouter,
  RouterProvider,
  createMemoryRouter,
} from "react-router";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { appRoutes } from "@/routes";
import { Sidebar } from "@/components/layout/sidebar";
import { renderWithProviders, render } from "@/test/test-utils";
import { DocumentStatusBadge } from "@/features/documents/document-status-badge";
import type { SessionRole } from "@/types/roles";

function renderAt(path: string, role: SessionRole | null) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  return renderWithProviders(<RouterProvider router={router} />, {
    authRole: role,
  });
}

// ---------------------------------------------------------------------------
// Applicant documents
// ---------------------------------------------------------------------------
describe("applicant documents page", () => {
  it("renders for APPLICANT at /documents", async () => {
    renderAt("/documents", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "My documents" }),
    ).toBeInTheDocument();
  });

  it("shows the mock data notice and requirements", async () => {
    renderAt("/documents", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "My documents" });
    expect(screen.getByTestId("mock-data-notice")).toBeInTheDocument();
    expect((await screen.findAllByText("National ID card")).length).toBeGreaterThan(0);
  });

  it("lists uploaded documents with their status", async () => {
    renderAt("/documents", "APPLICANT");
    expect((await screen.findAllByText("National ID")).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Land sketch").length).toBeGreaterThan(0);
  });

  it("shows the upload panel with the development notice", async () => {
    renderAt("/documents", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "My documents" });
    expect(screen.getByTestId("upload-dev-notice")).toBeInTheDocument();
  });

  it("requires a description before attaching a file", async () => {
    const user = userEvent.setup();
    renderAt("/documents", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "My documents" });
    await user.click(screen.getByRole("button", { name: /attach file/i }));
    expect(
      await screen.findByText(
        "Please provide a description before attaching a file.",
      ),
    ).toBeInTheDocument();
  });

  it("denies CADASTRAL_SURVEYOR from /documents", async () => {
    renderAt("/documents", "CADASTRAL_SURVEYOR");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Officer document review
// ---------------------------------------------------------------------------
describe("officer document review page", () => {
  it("renders for REGISTRATION_OFFICER at /documents", async () => {
    renderAt("/documents", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Document review" }),
    ).toBeInTheDocument();
  });

  it("lists documents awaiting verification", async () => {
    renderAt("/documents", "REGISTRATION_OFFICER");
    expect(await screen.findByTestId("document-review-list")).toBeInTheDocument();
  });

  it("shows a dev notice when a document is verified", async () => {
    const user = userEvent.setup();
    renderAt("/documents", "REGISTRATION_OFFICER");
    await screen.findByTestId("document-review-list");
    const verifyButtons = await screen.findAllByRole("button", {
      name: /mark as verified/i,
    });
    await user.click(verifyButtons[0]);
    expect(
      await screen.findByTestId("document-review-dev-notice"),
    ).toBeInTheDocument();
  });

  it("requires a reason to reject a document", async () => {
    const user = userEvent.setup();
    renderAt("/documents", "REGISTRATION_OFFICER");
    const card = await screen.findByTestId("document-review-1");
    await user.click(within(card).getByRole("button", { name: /reject/i }));
    expect(
      await within(card).findByText(
        "A reason is required to reject a document.",
      ),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Manager document oversight
// ---------------------------------------------------------------------------
describe("manager documents page", () => {
  it("renders for MANAGER at /documents", async () => {
    renderAt("/documents", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Documents" }),
    ).toBeInTheDocument();
  });

  it("shows the document overview and full list", async () => {
    renderAt("/documents", "MANAGER");
    expect(await screen.findByText(/documents on record/i)).toBeInTheDocument();
    expect(await screen.findByText("national_id.pdf")).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Document details
// ---------------------------------------------------------------------------
describe("document details page", () => {
  it("renders details for APPLICANT at /documents/:id", async () => {
    renderAt("/documents/1", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Document details" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("national_id.pdf")).toBeInTheDocument();
  });

  it("states that preview and download are unavailable", async () => {
    renderAt("/documents/1", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Document details" });
    expect(
      await screen.findByTestId("document-preview-unavailable"),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Navigation
// ---------------------------------------------------------------------------
describe("documents navigation", () => {
  it("shows a Documents link for a manager session", () => {
    renderWithProviders(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>,
      { authRole: "MANAGER" },
    );
    expect(screen.getByRole("link", { name: "Documents" })).toHaveAttribute(
      "href",
      "/documents",
    );
  });
});

// ---------------------------------------------------------------------------
// DocumentStatusBadge component
// ---------------------------------------------------------------------------
describe("DocumentStatusBadge", () => {
  it("renders the correct label", () => {
    render(<DocumentStatusBadge status="VERIFIED" />);
    expect(screen.getByText("Verified")).toBeInTheDocument();
  });
});
