import { RouterProvider, createMemoryRouter } from "react-router";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { appRoutes } from "@/routes";
import { renderWithProviders } from "@/test/test-utils";

/** Render the full router at a path with an APPLICANT session. */
function renderAt(path: string) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  return renderWithProviders(<RouterProvider router={router} />, {
    authRole: "APPLICANT",
  });
}

// ---------------------------------------------------------------------------
// Applications list page
// ---------------------------------------------------------------------------

describe("applications list page", () => {
  it("renders the applications list page at /applications", async () => {
    renderAt("/applications");
    expect(
      await screen.findByRole("heading", { level: 1, name: "My applications" }),
    ).toBeInTheDocument();
  });

  it("shows mock-data notice and application rows instead of the old placeholder", async () => {
    renderAt("/applications");
    await screen.findByRole("heading", { level: 1, name: "My applications" });
    // The new page shows mock data with a notice, not the Phase 2B empty-state card.
    expect(await screen.findByTestId("mock-data-notice")).toBeInTheDocument();
    expect(await screen.findByText("APP-2026-A1B2C3D4")).toBeInTheDocument();
  });

  it("links to the new application wizard via the header button", async () => {
    renderAt("/applications");
    const link = await screen.findByRole("link", { name: /^New application$/i });
    expect(link).toHaveAttribute("href", "/applications/new");
  });
});

// ---------------------------------------------------------------------------
// Step 1 — service selection
// ---------------------------------------------------------------------------

describe("new application wizard – step 1 service", () => {
  it("renders the service selection step by default", async () => {
    renderAt("/applications/new");
    expect(
      await screen.findByRole("heading", { level: 1, name: "New application" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Service selection" })).toBeInTheDocument();
  });

  it("shows all six service categories", async () => {
    renderAt("/applications/new");
    await screen.findByRole("form", { name: "Service selection" });
    expect(screen.getByText("Land registration")).toBeInTheDocument();
    expect(screen.getByText("Ownership transfer")).toBeInTheDocument();
    expect(screen.getByText("Partial transfer / subdivision")).toBeInTheDocument();
    expect(screen.getByText("Mortgage registration")).toBeInTheDocument();
    expect(screen.getByText("Lease registration")).toBeInTheDocument();
    expect(screen.getByText("Record correction")).toBeInTheDocument();
  });

  it("requires a category selection before continuing", async () => {
    const user = userEvent.setup();
    renderAt("/applications/new");
    await screen.findByRole("form", { name: "Service selection" });
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(
      await screen.findByText("Please select a service category."),
    ).toBeInTheDocument();
  });

  it("advances to applicant details after selecting a category", async () => {
    const user = userEvent.setup();
    renderAt("/applications/new");
    await screen.findByRole("form", { name: "Service selection" });
    await user.click(screen.getByText("Land registration"));
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(
      await screen.findByRole("form", { name: "Applicant personal details" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Step 2 — applicant details
// ---------------------------------------------------------------------------

describe("new application wizard – step 2 applicant details", () => {
  async function goToStep2() {
    const user = userEvent.setup();
    renderAt("/applications/new");
    await screen.findByRole("form", { name: "Service selection" });
    await user.click(screen.getByText("Land registration"));
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await screen.findByRole("form", { name: "Applicant personal details" });
    return user;
  }

  it("requires first name and last name", async () => {
    const user = await goToStep2();
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => {
      expect(screen.getByText("First name is required.")).toBeInTheDocument();
      expect(screen.getByText("Last name is required.")).toBeInTheDocument();
    });
  });

  it("validates email format when provided", async () => {
    const user = await goToStep2();
    await user.type(screen.getByLabelText(/email address/i), "not-an-email");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => {
      expect(
        screen.getByText("Must be a valid email address."),
      ).toBeInTheDocument();
    });
  });

  it("advances to land location when required fields are valid", async () => {
    const user = await goToStep2();
    await user.type(screen.getByLabelText(/^first name/i), "Musa");
    await user.type(screen.getByLabelText(/^last name/i), "Ibrahim");
    const sexSelect = screen.getByLabelText(/^sex/i);
    await user.selectOptions(sexSelect, "MALE");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(
      await screen.findByRole("form", { name: "Land location" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Step 3 — land location
// ---------------------------------------------------------------------------

describe("new application wizard – step 3 land location", () => {
  async function goToStep3() {
    const user = userEvent.setup();
    renderAt("/applications/new");
    // Step 1
    await screen.findByRole("form", { name: "Service selection" });
    await user.click(screen.getByText("Land registration"));
    await user.click(screen.getByRole("button", { name: "Continue" }));
    // Step 2
    await screen.findByRole("form", { name: "Applicant personal details" });
    await user.type(screen.getByLabelText(/^first name/i), "Musa");
    await user.type(screen.getByLabelText(/^last name/i), "Ibrahim");
    await user.selectOptions(screen.getByLabelText(/^sex/i), "MALE");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    // Step 3
    await screen.findByRole("form", { name: "Land location" });
    return user;
  }

  it("requires all four location fields", async () => {
    const user = await goToStep3();
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => {
      expect(screen.getByText("Kebele is required.")).toBeInTheDocument();
      expect(screen.getByText("Block number is required.")).toBeInTheDocument();
      expect(screen.getByText("Plot number is required.")).toBeInTheDocument();
    });
  });

  it("validates the area as a positive number", async () => {
    const user = await goToStep3();
    await user.type(screen.getByLabelText(/^kebele/i), "Kurfachele");
    await user.type(screen.getByLabelText(/^block number/i), "B-12");
    await user.type(screen.getByLabelText(/^plot number/i), "P-04");
    await user.type(screen.getByLabelText(/stated area/i), "0");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => {
      expect(
        screen.getByText("Area must be greater than zero."),
      ).toBeInTheDocument();
    });
  });

  it("advances to documents with valid location data", async () => {
    const user = await goToStep3();
    await user.type(screen.getByLabelText(/^kebele/i), "Kurfachele");
    await user.type(screen.getByLabelText(/^block number/i), "B-12");
    await user.type(screen.getByLabelText(/^plot number/i), "P-04");
    await user.type(screen.getByLabelText(/stated area/i), "250");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(
      await screen.findByRole("region", { name: "Supporting documents" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Step 4 — documents
// ---------------------------------------------------------------------------

describe("new application wizard – step 4 supporting documents", () => {
  it("shows the dev-only notice that files are not uploaded", async () => {
    const user = userEvent.setup();
    renderAt("/applications/new");

    await screen.findByRole("form", { name: "Service selection" });
    await user.click(screen.getByText("Land registration"));
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("form", { name: "Applicant personal details" });
    await user.type(screen.getByLabelText(/^first name/i), "Musa");
    await user.type(screen.getByLabelText(/^last name/i), "Ibrahim");
    await user.selectOptions(screen.getByLabelText(/^sex/i), "MALE");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("form", { name: "Land location" });
    await user.type(screen.getByLabelText(/^kebele/i), "Kurfachele");
    await user.type(screen.getByLabelText(/^block number/i), "B-12");
    await user.type(screen.getByLabelText(/^plot number/i), "P-04");
    await user.type(screen.getByLabelText(/stated area/i), "250");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("region", { name: "Supporting documents" });
    expect(screen.getByTestId("documents-dev-notice")).toBeInTheDocument();
  });

  it("requires a description before attaching a file", async () => {
    const user = userEvent.setup();
    renderAt("/applications/new");

    await screen.findByRole("form", { name: "Service selection" });
    await user.click(screen.getByText("Land registration"));
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("form", { name: "Applicant personal details" });
    await user.type(screen.getByLabelText(/^first name/i), "Musa");
    await user.type(screen.getByLabelText(/^last name/i), "Ibrahim");
    await user.selectOptions(screen.getByLabelText(/^sex/i), "MALE");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("form", { name: "Land location" });
    await user.type(screen.getByLabelText(/^kebele/i), "Kurfachele");
    await user.type(screen.getByLabelText(/^block number/i), "B-12");
    await user.type(screen.getByLabelText(/^plot number/i), "P-04");
    await user.type(screen.getByLabelText(/stated area/i), "250");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("region", { name: "Supporting documents" });
    await user.click(screen.getByRole("button", { name: "Attach file" }));
    expect(
      await screen.findByText(
        "Please provide a description before attaching a file.",
      ),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Step 5 — review
// ---------------------------------------------------------------------------

describe("new application wizard – step 5 review", () => {
  async function goToReview() {
    const user = userEvent.setup();
    renderAt("/applications/new");

    await screen.findByRole("form", { name: "Service selection" });
    await user.click(screen.getByText("Land registration"));
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("form", { name: "Applicant personal details" });
    await user.type(screen.getByLabelText(/^first name/i), "Musa");
    await user.type(screen.getByLabelText(/^last name/i), "Ibrahim");
    await user.selectOptions(screen.getByLabelText(/^sex/i), "MALE");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("form", { name: "Land location" });
    await user.type(screen.getByLabelText(/^kebele/i), "Kurfachele");
    await user.type(screen.getByLabelText(/^block number/i), "B-12");
    await user.type(screen.getByLabelText(/^plot number/i), "P-04");
    await user.type(screen.getByLabelText(/stated area/i), "250");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    await screen.findByRole("region", { name: "Supporting documents" });
    await user.click(
      screen.getByRole("button", { name: "Continue to review" }),
    );

    await screen.findByRole("region", { name: "Application review" });
    return user;
  }

  it("shows the applicant's data in the review summary", async () => {
    await goToReview();
    expect(screen.getByText("Land registration")).toBeInTheDocument();
    expect(screen.getByText("Musa Ibrahim")).toBeInTheDocument();
    expect(screen.getByText("Kurfachele")).toBeInTheDocument();
  });

  it("shows the development notice that nothing is saved", async () => {
    await goToReview();
    expect(screen.getByTestId("review-dev-notice")).toBeInTheDocument();
  });

  it("requires the declaration checkbox before enabling Submit", async () => {
    await goToReview();
    const submit = screen.getByRole("button", { name: "Submit application" });
    expect(submit).toBeDisabled();
  });

  it("enables Submit after the declaration is checked", async () => {
    const user = await goToReview();
    const checkbox = screen.getByRole("checkbox");
    await user.click(checkbox);
    expect(
      screen.getByRole("button", { name: "Submit application" }),
    ).not.toBeDisabled();
  });

  it("shows the confirmation page after submission", async () => {
    const user = await goToReview();
    await user.click(screen.getByRole("checkbox"));
    await user.click(
      screen.getByRole("button", { name: "Submit application" }),
    );
    // The hook fires setTimeout(800ms); advance manually
    await waitFor(
      () =>
        expect(
          screen.queryByRole("heading", {
            level: 1,
            name: "Application recorded",
          }),
        ).toBeInTheDocument(),
      { timeout: 2000 },
    );
    expect(screen.getByTestId("submitted-dev-notice")).toBeInTheDocument();
  });

  it("allows editing a previous step from the review section", async () => {
    const user = await goToReview();
    // Click the first "Edit" button (Service card)
    const editButtons = screen.getAllByRole("button", { name: "Edit" });
    await user.click(editButtons[0]);
    expect(
      screen.getByRole("form", { name: "Service selection" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Step indicator
// ---------------------------------------------------------------------------

describe("step indicator", () => {
  it("renders a progress nav on the new application page", async () => {
    renderAt("/applications/new");
    // Wait for the wizard to settle first
    await screen.findByRole("form", { name: "Service selection" });
    const nav = screen.getByRole("navigation", { name: "Application progress" });
    expect(nav).toBeInTheDocument();
    // Five step items (ol > li)
    const items = nav.querySelectorAll("li");
    expect(items.length).toBe(5);
  });
});
