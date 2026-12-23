/**
 * Phase 3B tests: office appointments UI for all three roles.
 *
 * Uses mock fixtures, the placeholder auth context, and createMemoryRouter —
 * the same conventions as the Phase 3A tests. The appointment service (reads
 * and lifecycle mutations) and the application lookup are mocked, so no
 * backend is called; the mutation request contract is asserted directly.
 */
import { RouterProvider, createMemoryRouter } from "react-router";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { appRoutes } from "@/routes";
import { renderWithProviders, render } from "@/test/test-utils";
import { SlotPicker } from "@/features/appointments/slot-picker";
import { AppointmentStatusBadge } from "@/features/appointments/appointment-status-badge";
import { MOCK_AVAILABLE_SLOTS, MOCK_SCHEDULE } from "@/services/dev/appointments.mock";
import { ApiError } from "@/lib/api/client";
import type { SessionRole } from "@/types/roles";

const { appointmentServiceMock, lookupApplicationsMock } = vi.hoisted(() => ({
  appointmentServiceMock: {
    getAppointmentSchedule: vi.fn(),
    bookAppointment: vi.fn(),
    rescheduleAppointment: vi.fn(),
    cancelAppointment: vi.fn(),
    completeAppointment: vi.fn(),
    markAppointmentNoShow: vi.fn(),
    createAppointmentSchedule: vi.fn(),
    updateAppointmentSchedule: vi.fn(),
  },
  lookupApplicationsMock: vi.fn(),
}));

// Read fixtures come from the dev mocks; the schedule read and lifecycle
// mutations are stubbed so the UI's real service calls can be asserted and
// per-test overridden (e.g. an unconfigured schedule).
vi.mock("@/services/appointments", async () => {
  const mock = await import("@/services/dev/appointments.mock");
  return {
    getAvailableSlots: vi.fn((date: string) =>
      Promise.resolve(mock.MOCK_AVAILABLE_SLOTS.filter((s) => s.date === date)),
    ),
    getMyAppointments: vi.fn().mockResolvedValue(mock.MOCK_MY_APPOINTMENTS),
    getAllAppointments: vi.fn().mockResolvedValue(mock.MOCK_ALL_APPOINTMENTS),
    getAppointmentDetail: vi.fn((id: string | number) =>
      Promise.resolve(
        mock.MOCK_ALL_APPOINTMENTS.results.find((a) => a.id === Number(id)),
      ),
    ),
    ...appointmentServiceMock,
  };
});

// Keep the real booking-eligibility helper; only stub the network lookup.
vi.mock("@/services/application-lookup", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/services/application-lookup")>();
  return { ...actual, lookupApplications: lookupApplicationsMock };
});

const BOOKABLE_APPLICATION = {
  id: 3,
  reference_number: "APP-2026-I9J0K1L2",
  status: "SUBMITTED",
  status_display: "Submitted",
  application_type: {
    id: 1,
    name: "Land Transfer",
    code: "LAND_TRANSFER",
    requires_survey: true,
  },
};

beforeEach(() => {
  Object.values(appointmentServiceMock).forEach((fn) => fn.mockReset());
  appointmentServiceMock.getAppointmentSchedule.mockResolvedValue(MOCK_SCHEDULE);
  lookupApplicationsMock.mockReset();
  lookupApplicationsMock.mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [BOOKABLE_APPLICATION],
  });
});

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

  it("does not show the mock data notice (real API integration)", async () => {
    renderAt("/appointments", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Office appointments" });
    expect(screen.queryByTestId("mock-data-notice")).toBeNull();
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

  it("books a slot through the real API and confirms on success", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.bookAppointment.mockResolvedValue({ id: 99 });
    renderAt("/appointments", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Office appointments" });

    await user.click(screen.getByTestId("open-slot-picker"));

    const applicationSelect = await screen.findByLabelText("Application");
    await user.selectOptions(applicationSelect, "3");
    await user.type(
      screen.getByLabelText("Purpose"),
      "Document verification",
    );

    // Available slots require a date; nothing is fetched until one is chosen.
    fireEvent.change(screen.getByLabelText("Select date"), {
      target: { value: "2026-12-15" },
    });
    await screen.findByTestId("slot-picker");

    const radios = await screen.findAllByRole("radio");
    const firstAvailable = radios.find((r) => !r.hasAttribute("disabled"));
    await user.click(firstAvailable as HTMLElement);

    await user.click(screen.getByTestId("confirm-booking"));

    expect(await screen.findByTestId("booking-success")).toBeInTheDocument();
    expect(appointmentServiceMock.bookAppointment).toHaveBeenCalledWith({
      slot: 1,
      application: 3,
      purpose: "Document verification",
    });
  });

  it("shows the backend validation error instead of a success message", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.bookAppointment.mockRejectedValue(
      new ApiError({
        code: "validation",
        message: "Request failed with status 400.",
        status: 400,
        details: { slot: ["This slot is full."] },
      }),
    );
    renderAt("/appointments", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Office appointments" });

    await user.click(screen.getByTestId("open-slot-picker"));
    await user.selectOptions(await screen.findByLabelText("Application"), "3");
    await user.type(screen.getByLabelText("Purpose"), "Verify");
    fireEvent.change(screen.getByLabelText("Select date"), {
      target: { value: "2026-12-15" },
    });
    await screen.findByTestId("slot-picker");
    const radios = await screen.findAllByRole("radio");
    await user.click(radios.find((r) => !r.hasAttribute("disabled")) as HTMLElement);

    await user.click(screen.getByTestId("confirm-booking"));

    expect(
      await screen.findByText(/Time slot: This slot is full\./),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("booking-success")).toBeNull();
  });

  it("prevents duplicate submissions while the booking is pending", async () => {
    const user = userEvent.setup();
    let resolveBook: (value: unknown) => void = () => {};
    appointmentServiceMock.bookAppointment.mockImplementation(
      () => new Promise((resolve) => {
        resolveBook = resolve;
      }),
    );
    renderAt("/appointments", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Office appointments" });

    await user.click(screen.getByTestId("open-slot-picker"));
    await user.selectOptions(await screen.findByLabelText("Application"), "3");
    await user.type(screen.getByLabelText("Purpose"), "Verify");
    fireEvent.change(screen.getByLabelText("Select date"), {
      target: { value: "2026-12-15" },
    });
    await screen.findByTestId("slot-picker");
    const radios = await screen.findAllByRole("radio");
    await user.click(radios.find((r) => !r.hasAttribute("disabled")) as HTMLElement);

    await user.click(screen.getByTestId("confirm-booking"));

    await waitFor(() => {
      expect(screen.getByTestId("confirm-booking")).toBeDisabled();
    });
    expect(appointmentServiceMock.bookAppointment).toHaveBeenCalledTimes(1);

    resolveBook({ id: 99 });
    expect(await screen.findByTestId("booking-success")).toBeInTheDocument();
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

  it("books a slot for a walk-in applicant through the real API", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.bookAppointment.mockResolvedValue({ id: 99 });
    renderAt("/appointments", "REGISTRATION_OFFICER");
    await screen.findByRole("heading", { level: 1, name: "Office appointments" });

    await user.click(screen.getByTestId("open-officer-slot-picker"));
    await user.type(
      screen.getByLabelText("Application reference"),
      "APP-2026",
    );

    const applicationSelect = await screen.findByLabelText("Application");
    await user.selectOptions(applicationSelect, "3");
    await user.type(
      screen.getByLabelText("Purpose"),
      "Walk-in document submission",
    );
    fireEvent.change(screen.getByLabelText("Date"), {
      target: { value: "2026-12-15" },
    });
    await screen.findByTestId("slot-picker");
    const radios = await screen.findAllByRole("radio");
    await user.click(radios.find((r) => !r.hasAttribute("disabled")) as HTMLElement);

    await user.click(screen.getByTestId("officer-confirm-booking"));

    expect(await screen.findByTestId("officer-booking-success")).toBeInTheDocument();
    expect(appointmentServiceMock.bookAppointment).toHaveBeenCalledWith({
      slot: 1,
      application: 3,
      purpose: "Walk-in document submission",
    });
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

  it("saves schedule changes through the real PATCH endpoint", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.updateAppointmentSchedule.mockResolvedValue(
      MOCK_SCHEDULE,
    );
    renderAt("/appointments/schedule", "MANAGER");

    await user.click(await screen.findByTestId("save-schedule"));

    await waitFor(() =>
      expect(
        appointmentServiceMock.updateAppointmentSchedule,
      ).toHaveBeenCalledWith(
        1,
        expect.objectContaining({
          name: MOCK_SCHEDULE.name,
          working_days: [0, 1, 2, 3, 4],
          slot_duration_minutes: 30,
          default_capacity: 3,
          effective_to: null,
          is_active: true,
        }),
      ),
    );
    expect(
      await screen.findByTestId("schedule-save-success"),
    ).toBeInTheDocument();
  });

  it("creates a schedule through the real POST endpoint when none exists", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.getAppointmentSchedule.mockResolvedValue(null);
    appointmentServiceMock.createAppointmentSchedule.mockResolvedValue({
      ...MOCK_SCHEDULE,
      id: 2,
    });
    renderAt("/appointments/schedule", "MANAGER");

    expect(await screen.findByTestId("empty-state")).toBeInTheDocument();

    await user.type(
      await screen.findByLabelText(/Schedule name/),
      "New schedule",
    );
    fireEvent.change(screen.getByLabelText(/Effective from/), {
      target: { value: "2026-02-01" },
    });

    await user.click(screen.getByTestId("save-schedule"));

    await waitFor(() =>
      expect(
        appointmentServiceMock.createAppointmentSchedule,
      ).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "New schedule",
          effective_from: "2026-02-01",
          working_days: [0, 1, 2, 3, 4],
          is_active: true,
        }),
      ),
    );
    expect(
      await screen.findByTestId("schedule-save-success"),
    ).toBeInTheDocument();
  });

  it("shows the backend validation error and no success message", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.updateAppointmentSchedule.mockRejectedValue(
      new ApiError({
        code: "validation",
        message: "Request failed with status 400.",
        status: 400,
        details: { end_time: ["Closing time must be after opening time."] },
      }),
    );
    renderAt("/appointments/schedule", "MANAGER");

    await user.click(await screen.findByTestId("save-schedule"));

    expect(
      await screen.findByText(
        /Closing time: Closing time must be after opening time\./,
      ),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("schedule-save-success")).toBeNull();
  });

  it("surfaces a permission error without a success message", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.updateAppointmentSchedule.mockRejectedValue(
      new ApiError({
        code: "forbidden",
        message: "You do not have permission to perform this action.",
        status: 403,
      }),
    );
    renderAt("/appointments/schedule", "MANAGER");

    await user.click(await screen.findByTestId("save-schedule"));

    expect(
      await screen.findByText(
        "You do not have permission to perform this action.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("schedule-save-success")).toBeNull();
  });

  it("prevents duplicate submissions while the save is pending", async () => {
    const user = userEvent.setup();
    let resolveSave: (value: unknown) => void = () => {};
    appointmentServiceMock.updateAppointmentSchedule.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveSave = resolve;
        }),
    );
    renderAt("/appointments/schedule", "MANAGER");

    await user.click(await screen.findByTestId("save-schedule"));

    await waitFor(() =>
      expect(screen.getByTestId("save-schedule")).toBeDisabled(),
    );
    expect(
      appointmentServiceMock.updateAppointmentSchedule,
    ).toHaveBeenCalledTimes(1);

    resolveSave(MOCK_SCHEDULE);
    expect(
      await screen.findByTestId("schedule-save-success"),
    ).toBeInTheDocument();
  });

  it("confirms before deactivating an active schedule", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.updateAppointmentSchedule.mockResolvedValue({
      ...MOCK_SCHEDULE,
      is_active: false,
    });
    renderAt("/appointments/schedule", "MANAGER");

    const active = await screen.findByRole("checkbox", {
      name: "Schedule is active (accepts new bookings)",
    });
    await user.click(active);
    await user.click(screen.getByTestId("save-schedule"));

    const dialog = await screen.findByRole("dialog");
    expect(
      appointmentServiceMock.updateAppointmentSchedule,
    ).not.toHaveBeenCalled();

    await user.click(
      within(dialog).getByRole("button", { name: "Deactivate schedule" }),
    );

    await waitFor(() =>
      expect(
        appointmentServiceMock.updateAppointmentSchedule,
      ).toHaveBeenCalledWith(1, expect.objectContaining({ is_active: false })),
    );
  });

  it("activates an inactive schedule without a confirmation", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.getAppointmentSchedule.mockResolvedValue({
      ...MOCK_SCHEDULE,
      is_active: false,
    });
    appointmentServiceMock.updateAppointmentSchedule.mockResolvedValue(
      MOCK_SCHEDULE,
    );
    renderAt("/appointments/schedule", "MANAGER");

    const active = await screen.findByRole("checkbox", {
      name: "Schedule is active (accepts new bookings)",
    });
    expect(active).not.toBeChecked();
    await user.click(active);
    await user.click(screen.getByTestId("save-schedule"));

    expect(screen.queryByRole("dialog")).toBeNull();
    await waitFor(() =>
      expect(
        appointmentServiceMock.updateAppointmentSchedule,
      ).toHaveBeenCalledWith(1, expect.objectContaining({ is_active: true })),
    );
  });
});

// ---------------------------------------------------------------------------
// Appointment details + lifecycle actions
// ---------------------------------------------------------------------------
describe("appointment details page", () => {
  it("renders details for MANAGER", async () => {
    renderAt("/appointments/1", "MANAGER");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Appointment details" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("APP-2026-I9J0K1L2")).toBeInTheDocument();
  });

  it("lets a MANAGER complete an appointment through the real API", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.completeAppointment.mockResolvedValue({ id: 1 });
    renderAt("/appointments/1", "MANAGER");
    await screen.findByRole("heading", { name: "Manage status" });

    await user.click(screen.getByTestId("mark-completed"));

    expect(
      await screen.findByTestId("appointment-action-success"),
    ).toBeInTheDocument();
    expect(appointmentServiceMock.completeAppointment).toHaveBeenCalledWith("1");
  });

  it("lets a MANAGER mark an appointment no-show through the real API", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.markAppointmentNoShow.mockResolvedValue({ id: 1 });
    renderAt("/appointments/1", "MANAGER");
    await screen.findByRole("heading", { name: "Manage status" });

    await user.click(screen.getByTestId("mark-no-show"));

    expect(
      await screen.findByTestId("appointment-action-success"),
    ).toBeInTheDocument();
    expect(appointmentServiceMock.markAppointmentNoShow).toHaveBeenCalledWith("1");
  });

  it("cancels with an optional reason through the real API", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.cancelAppointment.mockResolvedValue({ id: 1 });
    renderAt("/appointments/1", "MANAGER");
    await screen.findByRole("heading", { name: "Manage status" });

    await user.click(screen.getByTestId("open-cancel-dialog"));
    const dialog = await screen.findByRole("dialog");
    await user.type(
      within(dialog).getByLabelText("Reason (optional)"),
      "No longer needed",
    );
    await user.click(
      within(dialog).getByRole("button", { name: "Cancel appointment" }),
    );

    await waitFor(() =>
      expect(appointmentServiceMock.cancelAppointment).toHaveBeenCalledWith(
        "1",
        "No longer needed",
      ),
    );
  });

  it("cancels without a reason when the field is left blank", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.cancelAppointment.mockResolvedValue({ id: 1 });
    renderAt("/appointments/1", "MANAGER");
    await screen.findByRole("heading", { name: "Manage status" });

    await user.click(screen.getByTestId("open-cancel-dialog"));
    const dialog = await screen.findByRole("dialog");
    await user.click(
      within(dialog).getByRole("button", { name: "Cancel appointment" }),
    );

    await waitFor(() =>
      expect(appointmentServiceMock.cancelAppointment).toHaveBeenCalledWith(
        "1",
        undefined,
      ),
    );
  });

  it("reschedules a BOOKED appointment to a new slot", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.rescheduleAppointment.mockResolvedValue({ id: 1 });
    renderAt("/appointments/1", "MANAGER");
    await screen.findByRole("heading", { name: "Reschedule appointment" });

    fireEvent.change(screen.getByLabelText("New date"), {
      target: { value: "2026-12-15" },
    });
    await screen.findByTestId("slot-picker");
    const radios = await screen.findAllByRole("radio");
    await user.click(radios.find((r) => !r.hasAttribute("disabled")) as HTMLElement);

    await user.click(screen.getByTestId("confirm-reschedule"));

    await waitFor(() =>
      expect(appointmentServiceMock.rescheduleAppointment).toHaveBeenCalledWith(
        "1",
        expect.objectContaining({ slot: 1 }),
      ),
    );
    expect(await screen.findByTestId("appointment-action-success")).toBeInTheDocument();
  });

  it("surfaces a permission error and shows no success message", async () => {
    const user = userEvent.setup();
    appointmentServiceMock.completeAppointment.mockRejectedValue(
      new ApiError({
        code: "forbidden",
        message: "You do not have permission to perform this action.",
        status: 403,
      }),
    );
    renderAt("/appointments/1", "MANAGER");
    await screen.findByRole("heading", { name: "Manage status" });

    await user.click(screen.getByTestId("mark-completed"));

    expect(
      await screen.findByText("You do not have permission to perform this action."),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("appointment-action-success")).toBeNull();
  });

  it("offers an APPLICANT cancel but no staff-only actions", async () => {
    renderAt("/appointments/1", "APPLICANT");
    await screen.findByRole("heading", { level: 1, name: "Appointment details" });

    expect(screen.queryByTestId("mark-completed")).toBeNull();
    expect(screen.queryByTestId("mark-no-show")).toBeNull();
    expect(await screen.findByTestId("open-cancel-dialog")).toBeInTheDocument();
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
