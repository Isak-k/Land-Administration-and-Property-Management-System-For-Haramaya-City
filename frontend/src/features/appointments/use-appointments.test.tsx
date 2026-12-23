/**
 * Appointment query-hook tests: loading / success / empty / error states, the
 * date-gated slot lookup, and the lifecycle mutation hooks with their query
 * invalidation. The appointment service is mocked — no network.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { serviceMock } = vi.hoisted(() => ({
  serviceMock: {
    getAppointmentSchedule: vi.fn(),
    getAvailableSlots: vi.fn(),
    getMyAppointments: vi.fn(),
    getAllAppointments: vi.fn(),
    getAppointmentDetail: vi.fn(),
    bookAppointment: vi.fn(),
    rescheduleAppointment: vi.fn(),
    cancelAppointment: vi.fn(),
    completeAppointment: vi.fn(),
    markAppointmentNoShow: vi.fn(),
    createAppointmentSchedule: vi.fn(),
    updateAppointmentSchedule: vi.fn(),
  },
}));

vi.mock("@/services/appointments", () => serviceMock);
vi.mock("@/services/application-lookup", () => ({
  lookupApplications: vi.fn(),
}));

import {
  useAppointmentSchedule,
  useAvailableSlots,
  useBookAppointment,
  useCancelAppointment,
  useCompleteAppointment,
  useCreateAppointmentSchedule,
  useMarkNoShowAppointment,
  useMyAppointments,
  useRescheduleAppointment,
  useUpdateAppointmentSchedule,
} from "@/features/appointments/use-appointments";

function createClient() {
  return new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
}

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  };
}

function createWrapper() {
  return wrapperFor(createClient());
}

describe("appointment query hooks", () => {
  beforeEach(() => {
    Object.values(serviceMock).forEach((fn) => fn.mockReset());
  });

  it("starts pending then exposes the loaded schedule", async () => {
    const schedule = { id: 1, name: "Main schedule" };
    serviceMock.getAppointmentSchedule.mockResolvedValue(schedule);

    const { result } = renderHook(() => useAppointmentSchedule(), {
      wrapper: createWrapper(),
    });

    expect(result.current.isPending).toBe(true);
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(schedule);
  });

  it("surfaces an explicit null schedule (no active schedule configured)", async () => {
    serviceMock.getAppointmentSchedule.mockResolvedValue(null);

    const { result } = renderHook(() => useAppointmentSchedule(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toBeNull();
  });

  it("does not request slots until a date is provided", () => {
    const { result } = renderHook(() => useAvailableSlots(undefined), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(serviceMock.getAvailableSlots).not.toHaveBeenCalled();
  });

  it("requests slots for the selected date", async () => {
    serviceMock.getAvailableSlots.mockResolvedValue([]);

    const { result } = renderHook(() => useAvailableSlots("2026-12-15"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(serviceMock.getAvailableSlots).toHaveBeenCalledWith(
      "2026-12-15",
      expect.anything(),
    );
  });

  it("returns an empty appointment page", async () => {
    serviceMock.getMyAppointments.mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    });

    const { result } = renderHook(() => useMyAppointments(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.results).toHaveLength(0);
  });

  it("exposes an error state when the request fails", async () => {
    serviceMock.getMyAppointments.mockRejectedValue(
      new Error("Request failed with status 403."),
    );

    const { result } = renderHook(() => useMyAppointments(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(Error);
  });
});

describe("appointment mutation hooks", () => {
  beforeEach(() => {
    Object.values(serviceMock).forEach((fn) => fn.mockReset());
  });

  it("books an appointment and invalidates the lists and slots", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.bookAppointment.mockResolvedValue({ id: 9 });

    const { result } = renderHook(() => useBookAppointment(), {
      wrapper: wrapperFor(client),
    });

    await result.current.mutateAsync({
      slot: 5,
      application: 3,
      purpose: "Document verification",
    });

    expect(serviceMock.bookAppointment).toHaveBeenCalledWith({
      slot: 5,
      application: 3,
      purpose: "Document verification",
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "mine"],
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "all"],
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "slots"],
    });
  });

  it("reschedules, forwarding the reason, and invalidates detail/lists/slots", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.rescheduleAppointment.mockResolvedValue({ id: 7 });

    const { result } = renderHook(() => useRescheduleAppointment(), {
      wrapper: wrapperFor(client),
    });

    await result.current.mutateAsync({ id: 7, slot: 12, reason: "Travelling" });

    expect(serviceMock.rescheduleAppointment).toHaveBeenCalledWith(7, {
      slot: 12,
      reason: "Travelling",
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "detail", "7"],
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "slots"],
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "mine"],
    });
  });

  it("cancels with a reason and invalidates detail/lists/slots", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.cancelAppointment.mockResolvedValue({ id: 7 });

    const { result } = renderHook(() => useCancelAppointment(), {
      wrapper: wrapperFor(client),
    });

    await result.current.mutateAsync({ id: 7, reason: "No longer needed" });

    expect(serviceMock.cancelAppointment).toHaveBeenCalledWith(
      7,
      "No longer needed",
    );
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "detail", "7"],
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "slots"],
    });
  });

  it("cancels without a reason (reason stays undefined)", async () => {
    serviceMock.cancelAppointment.mockResolvedValue({ id: 7 });

    const { result } = renderHook(() => useCancelAppointment(), {
      wrapper: createWrapper(),
    });

    await result.current.mutateAsync({ id: 7 });

    expect(serviceMock.cancelAppointment).toHaveBeenCalledWith(7, undefined);
  });

  it("completes and invalidates detail/lists but not slots (capacity unchanged)", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.completeAppointment.mockResolvedValue({ id: 7 });

    const { result } = renderHook(() => useCompleteAppointment(), {
      wrapper: wrapperFor(client),
    });

    await result.current.mutateAsync({ id: 7 });

    expect(serviceMock.completeAppointment).toHaveBeenCalledWith(7);
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "detail", "7"],
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "all"],
    });
    expect(invalidateSpy).not.toHaveBeenCalledWith({
      queryKey: ["appointments", "slots"],
    });
  });

  it("marks no-show and invalidates detail/lists but not slots", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.markAppointmentNoShow.mockResolvedValue({ id: 7 });

    const { result } = renderHook(() => useMarkNoShowAppointment(), {
      wrapper: wrapperFor(client),
    });

    await result.current.mutateAsync({ id: 7 });

    expect(serviceMock.markAppointmentNoShow).toHaveBeenCalledWith(7);
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "detail", "7"],
    });
    expect(invalidateSpy).not.toHaveBeenCalledWith({
      queryKey: ["appointments", "slots"],
    });
  });

  it("surfaces a failed mutation without invalidating queries", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.bookAppointment.mockRejectedValue(new Error("400 Bad Request"));

    const { result } = renderHook(() => useBookAppointment(), {
      wrapper: wrapperFor(client),
    });

    await expect(
      result.current.mutateAsync({ slot: 1, application: 1, purpose: "x" }),
    ).rejects.toThrow("400 Bad Request");

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(invalidateSpy).not.toHaveBeenCalled();
  });
});

describe("appointment schedule mutation hooks", () => {
  beforeEach(() => {
    Object.values(serviceMock).forEach((fn) => fn.mockReset());
  });

  it("creates a schedule and invalidates the schedule and slots", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.createAppointmentSchedule.mockResolvedValue({ id: 1 });

    const { result } = renderHook(() => useCreateAppointmentSchedule(), {
      wrapper: wrapperFor(client),
    });

    await result.current.mutateAsync({
      name: "Main schedule",
      office_location: "Main Campus",
      working_days: [0, 1, 2, 3, 4],
      start_time: "08:30",
      end_time: "16:30",
      slot_duration_minutes: 30,
      default_capacity: 3,
      effective_from: "2026-01-01",
    });

    expect(serviceMock.createAppointmentSchedule).toHaveBeenCalledWith({
      name: "Main schedule",
      office_location: "Main Campus",
      working_days: [0, 1, 2, 3, 4],
      start_time: "08:30",
      end_time: "16:30",
      slot_duration_minutes: 30,
      default_capacity: 3,
      effective_from: "2026-01-01",
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "schedule"],
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "slots"],
    });
  });

  it("updates a schedule by id and invalidates the schedule and slots", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.updateAppointmentSchedule.mockResolvedValue({ id: 1 });

    const { result } = renderHook(() => useUpdateAppointmentSchedule(), {
      wrapper: wrapperFor(client),
    });

    await result.current.mutateAsync({ scheduleId: 1, is_active: false });

    expect(serviceMock.updateAppointmentSchedule).toHaveBeenCalledWith(1, {
      is_active: false,
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "schedule"],
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["appointments", "slots"],
    });
  });

  it("surfaces a failed schedule update without invalidating queries", async () => {
    const client = createClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    serviceMock.updateAppointmentSchedule.mockRejectedValue(
      new Error("400 Bad Request"),
    );

    const { result } = renderHook(() => useUpdateAppointmentSchedule(), {
      wrapper: wrapperFor(client),
    });

    await expect(
      result.current.mutateAsync({ scheduleId: 1, default_capacity: 0 }),
    ).rejects.toThrow("400 Bad Request");

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(invalidateSpy).not.toHaveBeenCalled();
  });
});
