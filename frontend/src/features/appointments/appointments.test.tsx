/**
 * Phase 3B tests: office appointments UI for all three roles.
 *
 * Uses mock fixtures, the placeholder auth context, and createMemoryRouter —
 * the same conventions as the Phase 3A tests. No backend is called.
 */
import { RouterProvider, createMemoryRouter } from "react-router";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { appRoutes } from "@/routes";
import { renderWithProviders, render } from "@/test/test-utils";
import { SlotPicker } from "@/features/appointments/slot-picker";
import { AppointmentStatusBadge } from "@/features/appointments/appointment-status-badge";
import { MOCK_AVAILABLE_SLOTS } from "@/services/dev/appointments.mock";
import type { SessionRole } from "@/types/roles";

function renderAt(path: string, role: SessionRole | null) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  return renderWithProviders(<RouterProvider router={router} />, {
    authRole: role,
  });
}

// ---------------------------------------------------------------------------
// Applicant appointments
// ---------------------------------------------------------------------------
describe("applicant appointments page", () => {
  it("renders the page for APPLICANT at /appointments", async () => {
    renderAt("/appointments", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Office appointments" }),
    ).toBeInTheDocument();
  });

  it("shows the mock data notice", async () => {
    renderAt("/appointments", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Office appointments" });
    expect(screen.getByTestId("mock-data-notice")).toBeInTheDocument();
  });

  it("lists the applicant's own appointments", async () => {
    renderAt("/appointments", "APPLICANT");
    expect(await screen.findByText(/APP-2026-I9J0K1L2/)).toBeInTheDocument();
  });

  it("links each appointment to its details page", async () => {
    renderAt("/appointments", "APPLICANT");
    const link = await screen.findByRole("link", { name: "View details" });
    expect(link).toHaveAttribute("href", "/appointments/1");
  });

  it("books a slot and shows the development confirmation", async () => {
    const user = userEvent.setup();
    renderAt("/appointments", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Office appointments" });

    await user.click(screen.getByTestId("open-slot-picker"));
    await screen.findByTestId("slot-picker");

    const radios = await screen.findAllByRole("radio");
    const firstAvailable = radios.find((r) => !r.hasAttribute("disabled"));
    expect(firstAvailable).toBeDefined();
    await user.click(firstAvailable as HTMLElement);

    await user.click(screen.getByTestId("confirm-booking"));
    expect(await screen.findByTestId("booking-dev-notice")).toBeInTheDocument();
  });

  it("denies CADASTRAL_SURVEYOR from /appointments", async () => {
    renderAt("/appointments", "CADASTRAL_SURVEYOR");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Officer appointments
// ---------------------------------------------------------------------------
describe("officer appointments page", () => {
  it("renders the page for REGISTRATION_OFFICER", async () => {
    renderAt("/appointments", "REGISTRATION_OFFICER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Office appointments" }),
    ).toBeInTheDocument();
  });

  it("lists all booked appointments", async () => {
    renderAt("/appointments", "REGISTRATION_OFFICER");
    expect(await screen.findByText("APP-2026-I9J0K1L2")).toBeInTheDocument();
    expect(screen.getByText("APP-2026-A1B2C3D4")).toBeInTheDocument();
  });

  it("links bookings to their detail pages", async () => {
    renderAt("/appointments", "REGISTRATION_OFFICER");
    const links = await screen.findAllByRole("link", { name: "View" });
    expect(links.some((l) => l.getAttribute("href") === "/appointments/2")).toBe(
      true,
    );
  });

  it("opens the walk-in booking slot picker", async () => {
    const user = userEvent.setup();
    renderAt("/appointments", "REGISTRATION_OFFICER");
    await screen.findByRole("heading", { level: 1, name: "Office appointments" });
    await user.click(screen.getByTestId("open-officer-slot-picker"));
    expect(await screen.findByTestId("slot-picker")).toBeInTheDocument();
  });

  it("denies APPLICANT-at-schedule route access to MANAGER-only config", async () => {
    renderAt("/appointments/schedule", "APPLICANT");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Access denied" }),
    ).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Manager appointments overview
// ---------------------------------------------------------------------------
describe("manager appointments overview", () => {
  it("renders for MANAGER with the schedule summary", async () => {
    renderAt("/appointments", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Appointments" }),
    ).toBeInTheDocument();
    expect(await screen.findByTestId("schedule-summary")).toBeInTheDocument();
  });

  it("links to the schedule configuration page", async () => {
    renderAt("/appointments", "MANAGER");
    const link = await screen.findByRole("link", { name: /configure schedule/i });
    expect(link).toHaveAttribute("href", "/appointments/schedule");
  });

  it("shows all bookings", async () => {
    renderAt("/appointments", "MANAGER");
    expect(await screen.findByText("APP-2026-A1B2C3D4")).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Manager schedule configuration
// ---------------------------------------------------------------------------
describe("manager schedule configuration", () => {
  it("renders for MANAGER at /appointments/schedule", async () => {
    renderAt("/appointments/schedule", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Appointment schedule" }),
    ).toBeInTheDocument();
  });

  it("reflects loaded working days in the day checkboxes", async () => {
    renderAt("/appointments/schedule", "MANAGER");
    await screen.findByRole("heading", { level: 1, name: "Appointment schedule" });
    // Mock schedule works Monday–Friday, so Friday is checked and Saturday is not.
    const friday = await screen.findByRole("checkbox", { name: "Friday" });
    const saturday = screen.getByRole("checkbox", { name: "Saturday" });
    expect(friday).toBeChecked();
    expect(saturday).not.toBeChecked();
  });

  it("reflects the schedule active status from loaded data", async () => {
    renderAt("/appointments/schedule", "MANAGER");
    const active = await screen.findByRole("checkbox", {
      name: "Schedule is active (accepts new bookings)",
    });
    expect(active).toBeChecked();
  });

  it("toggles a working day when selected", async () => {
    const user = userEvent.setup();
    renderAt("/appointments/schedule", "MANAGER");
    const saturday = await screen.findByRole("checkbox", { name: "Saturday" });
    await user.click(saturday);
    expect(saturday).toBeChecked();
  });

  it("shows the development save notice on submit", async () => {
    const user = userEvent.setup();
    renderAt("/appointments/schedule", "MANAGER");
    await user.click(await screen.findByTestId("save-schedule"));
    expect(await screen.findByTestId("schedule-save-notice")).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Appointment details + status management
// ---------------------------------------------------------------------------
describe("appointment details page", () => {
  it("renders details for MANAGER", async () => {
    renderAt("/appointments/1", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Appointment details" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("APP-2026-I9J0K1L2")).toBeInTheDocument();
  });

  it("lets a MANAGER change the status and shows a dev notice", async () => {
    const user = userEvent.setup();
    renderAt("/appointments/1", "MANAGER");
    await screen.findByRole("heading", { name: "Manage status" });
    await user.click(screen.getByRole("button", { name: /mark completed/i }));
    expect(
      await screen.findByTestId("appointment-status-dev-notice"),
    ).toBeInTheDocument();
    expect(screen.getByText("Completed")).toBeInTheDocument();
  });

  it("does not offer status management to an APPLICANT", async () => {
    renderAt("/appointments/1", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Appointment details" });
    expect(screen.queryByRole("heading", { name: "Manage status" })).toBeNull();
  });
});

// ---------------------------------------------------------------------------
// SlotPicker component
// ---------------------------------------------------------------------------
describe("SlotPicker", () => {
  it("disables full slots and enables available ones", () => {
    render(
      <SlotPicker
        slots={MOCK_AVAILABLE_SLOTS}
        selected={null}
        onSelect={() => {}}
      />,
    );
    const radios = screen.getAllByRole("radio");
    // Slot 2 is fully booked (remaining_capacity 0).
    const full = radios.find((r) =>
      (r.getAttribute("aria-label") ?? "").includes("0 of 3 remaining"),
    );
    expect(full).toBeDefined();
    expect(full as HTMLElement).toBeDisabled();
  });

  it("renders an empty state when there are no slots", () => {
    render(<SlotPicker slots={[]} selected={null} onSelect={() => {}} />);
    expect(screen.getByTestId("slots-empty")).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// AppointmentStatusBadge component
// ---------------------------------------------------------------------------
describe("AppointmentStatusBadge", () => {
  it("renders the correct label", () => {
    render(<AppointmentStatusBadge status="BOOKED" />);
    expect(screen.getByText("Booked")).toBeInTheDocument();
  });
});
