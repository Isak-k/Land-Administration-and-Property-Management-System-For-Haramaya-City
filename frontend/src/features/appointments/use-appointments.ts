import { useQuery } from "@tanstack/react-query";
import type {
  AppointmentSchedule,
  AppointmentSlot,
  OfficeAppointment,
} from "@/types/appointments-api";
import type { PaginatedResponse } from "@/types/application-api";
import {
  MOCK_SCHEDULE,
  MOCK_AVAILABLE_SLOTS,
  MOCK_MY_APPOINTMENTS,
  MOCK_ALL_APPOINTMENTS,
  simulateDelay,
} from "@/services/dev/appointments.mock";

/**
 * Appointment query keys.
 *
 * Keys include a "mock" segment. When the backend endpoint exists, replace
 * the queryFn with apiClient.request() and remove the "mock" segment.
 */
export const appointmentQueryKeys = {
  schedule: ["appointments", "mock", "schedule"] as const,
  availableSlots: (date?: string) =>
    ["appointments", "mock", "slots", date ?? ""] as const,
  myAppointments: ["appointments", "mock", "mine"] as const,
  allAppointments: ["appointments", "mock", "all"] as const,
  detail: (id: string | number) =>
    ["appointments", "mock", "detail", String(id)] as const,
};

/**
 * Returns the active appointment schedule (manager configuration).
 *
 * MOCK: Uses dev-only fixture data. No API call is made.
 * Replace the queryFn with:
 *   apiClient.request<AppointmentSchedule>({
 *     path: "/appointments/schedule/",
 *     signal,
 *   })
 * when GET /api/appointments/schedule/ is in the agreed contract.
 */
export function useAppointmentSchedule() {
  return useQuery<AppointmentSchedule>({
    queryKey: appointmentQueryKeys.schedule,
    queryFn: () => simulateDelay(MOCK_SCHEDULE),
    staleTime: 120_000,
  });
}

/**
 * Returns available appointment slots, optionally filtered by date.
 *
 * MOCK: Uses dev-only fixture data.
 * Replace with:
 *   apiClient.request<AppointmentSlot[]>({
 *     path: "/appointments/slots/",
 *     query: { date },
 *     signal,
 *   })
 */
export function useAvailableSlots(date?: string) {
  return useQuery<AppointmentSlot[]>({
    queryKey: appointmentQueryKeys.availableSlots(date),
    queryFn: () => {
      const slots = date
        ? MOCK_AVAILABLE_SLOTS.filter((s) => s.date === date)
        : MOCK_AVAILABLE_SLOTS;
      return simulateDelay(slots);
    },
    staleTime: 60_000,
  });
}

/**
 * Returns appointments for the authenticated applicant.
 *
 * MOCK: Uses dev-only fixture data.
 * Replace with:
 *   apiClient.request<PaginatedResponse<OfficeAppointment>>({
 *     path: "/appointments/mine/",
 *     signal,
 *   })
 */
export function useMyAppointments() {
  return useQuery<PaginatedResponse<OfficeAppointment>>({
    queryKey: appointmentQueryKeys.myAppointments,
    queryFn: () => simulateDelay(MOCK_MY_APPOINTMENTS),
    staleTime: 60_000,
  });
}

/**
 * Returns all appointments (officer / manager view).
 *
 * MOCK: Uses dev-only fixture data.
 * Replace with:
 *   apiClient.request<PaginatedResponse<OfficeAppointment>>({
 *     path: "/appointments/",
 *     signal,
 *   })
 */
export function useAllAppointments() {
  return useQuery<PaginatedResponse<OfficeAppointment>>({
    queryKey: appointmentQueryKeys.allAppointments,
    queryFn: () => simulateDelay(MOCK_ALL_APPOINTMENTS),
    staleTime: 60_000,
  });
}

/**
 * Returns a single appointment by numeric ID.
 *
 * MOCK: looks the appointment up in the dev fixture set.
 * Replace with:
 *   apiClient.request<OfficeAppointment>({
 *     path: `/appointments/${id}/`,
 *     signal,
 *   })
 */
export function useAppointmentDetail(id: string | number | undefined) {
  return useQuery<OfficeAppointment>({
    queryKey: appointmentQueryKeys.detail(id ?? ""),
    queryFn: () => {
      const numericId = Number(id);
      const appt = MOCK_ALL_APPOINTMENTS.results.find((a) => a.id === numericId);
      if (!appt) {
        return Promise.reject(
          new Error(`Appointment ${String(id)} not found in mock data.`),
        );
      }
      return simulateDelay(appt);
    },
    enabled: id !== undefined && id !== "",
    staleTime: 60_000,
  });
}
