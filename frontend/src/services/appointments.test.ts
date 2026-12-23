/**
 * Appointment service tests: verifies the exact request paths, query strings
 * and filters sent to the backend through the shared API client
 * (docs/API/API_CONTRACT.md §13). The apiClient is mocked — no network.
 */
import { beforeEach, describe, expect, it, vi } from "vitest";

const { requestMock } = vi.hoisted(() => ({ requestMock: vi.fn() }));

vi.mock("@/lib/api", () => ({
  apiClient: { request: requestMock },
}));

import {
  bookAppointment,
  cancelAppointment,
  completeAppointment,
  createAppointmentSchedule,
  getAllAppointments,
  getAppointmentDetail,
  getAppointmentSchedule,
  getAvailableSlots,
  getMyAppointments,
  markAppointmentNoShow,
  rescheduleAppointment,
  updateAppointmentSchedule,
  type AppointmentSchedulePayload,
} from "@/services/appointments";

describe("appointment service", () => {
  beforeEach(() => {
    requestMock.mockReset();
  });

  it("reads the active schedule from /appointments/schedule/", async () => {
    requestMock.mockResolvedValue(null);

    await expect(getAppointmentSchedule()).resolves.toBeNull();
    expect(requestMock).toHaveBeenCalledWith({
      path: "/appointments/schedule/",
      signal: undefined,
    });
  });

  it("returns a configured schedule unchanged", async () => {
    const schedule = { id: 1, name: "Main schedule" };
    requestMock.mockResolvedValue(schedule);

    await expect(getAppointmentSchedule()).resolves.toBe(schedule);
  });

  it("sends the required date to /appointments/slots/", async () => {
    requestMock.mockResolvedValue([]);

    await getAvailableSlots("2026-12-15");

    expect(requestMock).toHaveBeenCalledWith({
      path: "/appointments/slots/",
      query: { date: "2026-12-15" },
      signal: undefined,
    });
  });

  it("reads the applicant's own bookings from /appointments/mine/ with pagination", async () => {
    requestMock.mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    });

    await getMyAppointments({ page: 2 });

    expect(requestMock).toHaveBeenCalledWith({
      path: "/appointments/mine/",
      query: { page: 2 },
      signal: undefined,
    });
  });

  it("forwards staff list filters to /appointments/", async () => {
    requestMock.mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    });

    await getAllAppointments({ status: "BOOKED", ordering: "-created_at", page: 1 });

    expect(requestMock).toHaveBeenCalledWith({
      path: "/appointments/",
      query: {
        status: "BOOKED",
        application: undefined,
        date: undefined,
        booked_by: undefined,
        ordering: "-created_at",
        page: 1,
      },
      signal: undefined,
    });
  });

  it("reads a single booking from /appointments/{id}/", async () => {
    requestMock.mockResolvedValue({ id: 7 });

    await getAppointmentDetail(7);

    expect(requestMock).toHaveBeenCalledWith({
      path: "/appointments/7/",
      signal: undefined,
    });
  });

  it("represents the applicant restricted shape without staff-only fields", async () => {
    // Backend applicant responses omit `notes` and `booked_by_name`.
    const applicantBooking = {
      id: 1,
      slot: { id: 1 },
      application_id: 3,
      application_reference: "APP-2026-I9J0K1L2",
      primary_applicant_name: "Lema Tesfaye",
      purpose: "Document verification",
      status: "BOOKED",
      created_at: "2026-12-10T09:00:00Z",
    };
    requestMock.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [applicantBooking],
    });

    const page = await getMyAppointments();

    expect(page.results[0]).not.toHaveProperty("notes");
    expect(page.results[0]).not.toHaveProperty("booked_by_name");
  });
});

describe("appointment service mutations", () => {
  beforeEach(() => {
    requestMock.mockReset();
  });

  it("books via POST /appointments/ with slot, application and purpose", async () => {
    requestMock.mockResolvedValue({ id: 9 });

    await bookAppointment({ slot: 5, application: 3, purpose: "Document verification" });

    expect(requestMock).toHaveBeenCalledWith({
      method: "POST",
      path: "/appointments/",
      body: { slot: 5, application: 3, purpose: "Document verification" },
      signal: undefined,
    });
  });

  it("includes notes when booking only if provided", async () => {
    requestMock.mockResolvedValue({ id: 9 });

    await bookAppointment({
      slot: 5,
      application: 3,
      purpose: "Walk-in",
      notes: "Bring originals",
    });

    expect(requestMock).toHaveBeenCalledWith(
      expect.objectContaining({
        body: {
          slot: 5,
          application: 3,
          purpose: "Walk-in",
          notes: "Bring originals",
        },
      }),
    );
  });

  it("reschedules via PATCH /appointments/{id}/ with the new slot", async () => {
    requestMock.mockResolvedValue({ id: 7 });

    await rescheduleAppointment(7, { slot: 12 });

    expect(requestMock).toHaveBeenCalledWith({
      method: "PATCH",
      path: "/appointments/7/",
      body: { slot: 12 },
      signal: undefined,
    });
  });

  it("includes the reschedule reason only if provided", async () => {
    requestMock.mockResolvedValue({ id: 7 });

    await rescheduleAppointment(7, { slot: 12, reason: "Travelling" });

    expect(requestMock).toHaveBeenCalledWith(
      expect.objectContaining({ body: { slot: 12, reason: "Travelling" } }),
    );
  });

  it("cancels via POST /appointments/{id}/cancel/ with an optional reason", async () => {
    requestMock.mockResolvedValue({ id: 7 });

    await cancelAppointment(7);
    expect(requestMock).toHaveBeenLastCalledWith({
      method: "POST",
      path: "/appointments/7/cancel/",
      body: {},
      signal: undefined,
    });

    await cancelAppointment(7, "No longer needed");
    expect(requestMock).toHaveBeenLastCalledWith({
      method: "POST",
      path: "/appointments/7/cancel/",
      body: { reason: "No longer needed" },
      signal: undefined,
    });
  });

  it("completes via POST /appointments/{id}/complete/", async () => {
    requestMock.mockResolvedValue({ id: 7 });

    await completeAppointment(7);

    expect(requestMock).toHaveBeenCalledWith({
      method: "POST",
      path: "/appointments/7/complete/",
      signal: undefined,
    });
  });

  it("marks no-show via POST /appointments/{id}/no-show/", async () => {
    requestMock.mockResolvedValue({ id: 7 });

    await markAppointmentNoShow(7);

    expect(requestMock).toHaveBeenCalledWith({
      method: "POST",
      path: "/appointments/7/no-show/",
      signal: undefined,
    });
  });
});

describe("appointment schedule service", () => {
  beforeEach(() => {
    requestMock.mockReset();
  });

  const basePayload: AppointmentSchedulePayload = {
    name: "Main schedule",
    office_location: "Main Campus",
    working_days: [0, 1, 2, 3, 4],
    start_time: "08:30",
    end_time: "16:30",
    slot_duration_minutes: 30,
    default_capacity: 3,
    effective_from: "2026-01-01",
    effective_to: null,
    is_active: true,
  };

  it("creates via POST /appointments/schedule/ with every writable field", async () => {
    requestMock.mockResolvedValue({ id: 1 });

    await createAppointmentSchedule(basePayload);

    expect(requestMock).toHaveBeenCalledWith({
      method: "POST",
      path: "/appointments/schedule/",
      body: {
        name: "Main schedule",
        office_location: "Main Campus",
        working_days: [0, 1, 2, 3, 4],
        start_time: "08:30",
        end_time: "16:30",
        slot_duration_minutes: 30,
        default_capacity: 3,
        effective_from: "2026-01-01",
        effective_to: null,
        is_active: true,
      },
      signal: undefined,
    });
  });

  it("sends effective_to=null and omits is_active when not supplied on create", async () => {
    requestMock.mockResolvedValue({ id: 1 });

    await createAppointmentSchedule({
      name: basePayload.name,
      office_location: basePayload.office_location,
      working_days: basePayload.working_days,
      start_time: basePayload.start_time,
      end_time: basePayload.end_time,
      slot_duration_minutes: basePayload.slot_duration_minutes,
      default_capacity: basePayload.default_capacity,
      effective_from: basePayload.effective_from,
    });

    const body = requestMock.mock.calls[0][0].body as Record<string, unknown>;
    expect(body.effective_to).toBeNull();
    expect(body).not.toHaveProperty("is_active");
  });

  it("updates via PATCH /appointments/schedule/{id}/ with only the supplied fields", async () => {
    requestMock.mockResolvedValue({ id: 1 });

    await updateAppointmentSchedule(1, {
      default_capacity: 5,
      is_active: false,
    });

    expect(requestMock).toHaveBeenCalledWith({
      method: "PATCH",
      path: "/appointments/schedule/1/",
      body: { default_capacity: 5, is_active: false },
      signal: undefined,
    });
  });

  it("omits undefined fields so an update stays a true partial PATCH", async () => {
    requestMock.mockResolvedValue({ id: 1 });

    await updateAppointmentSchedule(1, { name: "Renamed" });

    const body = requestMock.mock.calls[0][0].body as Record<string, unknown>;
    expect(body).toEqual({ name: "Renamed" });
    expect(body).not.toHaveProperty("effective_to");
    expect(body).not.toHaveProperty("working_days");
  });
});
