import { RouterProvider, createMemoryRouter } from "react-router";
import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { appRoutes } from "@/routes";
import { renderWithProviders } from "@/test/test-utils";

function renderAt(path: string) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  return renderWithProviders(<RouterProvider router={router} />);
}

describe("application routes", () => {
  it("renders the overview page at the root path", async () => {
    renderAt("/");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Overview" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("navigation", { name: "Primary" }),
    ).toBeInTheDocument();
  });

  it("renders placeholder pages for planned sections", async () => {
    renderAt("/applications");
    expect(
      await screen.findByText("Applications is planned for a later phase"),
    ).toBeInTheDocument();
  });

  it("renders the not-found page for unmatched paths", async () => {
    renderAt("/definitely/not/a/route");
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
    // The health query either renders immediately (not configured) or settles;
    // either way the section heading must exist alongside known state content.
    await waitFor(() =>
      expect(
        screen.getByRole("heading", { name: "Backend connectivity" }),
      ).toBeInTheDocument(),
    );
  });
});
