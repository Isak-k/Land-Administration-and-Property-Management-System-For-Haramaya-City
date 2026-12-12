import { useState } from "react";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ConfirmationDialog } from "@/components/common/confirmation-dialog";
import { EmptyState } from "@/components/common/empty-state";
import { ErrorDisplay } from "@/components/common/error-display";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { renderWithProviders } from "@/test/test-utils";

describe("LoadingIndicator", () => {
  it("announces its status to assistive technology", () => {
    renderWithProviders(<LoadingIndicator label="Loading applications…" />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("Loading applications…");
  });
});

describe("EmptyState", () => {
  it("renders title, description, and optional action", () => {
    renderWithProviders(
      <EmptyState
        title="No applications yet"
        description="Submitted applications will appear here."
        action={<button type="button">Refresh list</button>}
      />,
    );
    expect(screen.getByText("No applications yet")).toBeInTheDocument();
    expect(
      screen.getByText("Submitted applications will appear here."),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Refresh list" }),
    ).toBeInTheDocument();
  });
});

describe("ErrorDisplay", () => {
  it("exposes an alert role with the failure message", () => {
    renderWithProviders(
      <ErrorDisplay title="Could not load records" message="The backend is unreachable." />,
    );
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Could not load records");
    expect(alert).toHaveTextContent("The backend is unreachable.");
  });

  it("invokes the retry handler from its retry button", async () => {
    const onRetry = vi.fn();
    const user = userEvent.setup();
    renderWithProviders(<ErrorDisplay onRetry={onRetry} />);

    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

describe("ConfirmationDialog", () => {
  function Harness({
    onConfirm,
  }: {
    onConfirm: () => void;
  }) {
    const [open, setOpen] = useState(true);
    return (
      <ConfirmationDialog
        open={open}
        onOpenChange={setOpen}
        title="Reject this application?"
        description="A rejection reason must be recorded by the Manager."
        confirmLabel="Reject application"
        cancelLabel="Keep reviewing"
        destructive
        onConfirm={onConfirm}
      />
    );
  }

  it("renders title and description when open", () => {
    renderWithProviders(<Harness onConfirm={() => undefined} />);
    expect(
      screen.getByRole("dialog", { name: "Reject this application?" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("A rejection reason must be recorded by the Manager."),
    ).toBeInTheDocument();
  });

  it("calls onConfirm when confirmed and closes when cancelled", async () => {
    const onConfirm = vi.fn();
    const user = userEvent.setup();

    const first = renderWithProviders(<Harness onConfirm={onConfirm} />);
    await user.click(screen.getByRole("button", { name: "Reject application" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
    first.unmount();

    // Cancel closes the dialog without confirming.
    const second = renderWithProviders(<Harness onConfirm={onConfirm} />);
    await user.click(screen.getByRole("button", { name: "Keep reviewing" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(onConfirm).toHaveBeenCalledTimes(1);
    second.unmount();
  });
});
