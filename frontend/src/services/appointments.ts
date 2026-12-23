/**
 * Appointment service — the single place that talks to the appointment API.
 *
 * Implements the read surface and the lifecycle mutations documented in
 * docs/API/API_CONTRACT.md §13:
 *   GET   /api/appointments/schedule/            -> AppointmentSchedule | null
 *   GET   /api/appointments/slots/?date=...      -> AppointmentSlot[]
 *   GET   /api/appointments/mine/                -> PaginatedResponse<ApplicantOfficeAppointment>
 *   GET   /api/appointments/                     -> PaginatedResponse<OfficeAppointment>
 *   GET   /api/appointments/{id}/                -> OfficeAppointment
 *   POST  /api/appointments/                     -> OfficeAppointment (book)
 *   PATCH /api/appointments/{id}/                -> OfficeAppointment (reschedule)
 *   POST  /api/appointments/{id}/cancel/         -> OfficeAppointment
 *   POST  /api/appointments/{id}/complete/       -> OfficeAppointment
 *   POST  /api/appointments/{id}/no-show/        -> OfficeAppointment
 *   POST  /api/appointments/schedule/            -> AppointmentSchedule (create)
 *   PATCH /api/appointments/schedule/{id}/       -> AppointmentSchedule (update)
 *
 * Every request goes through the shared authenticated API client, so the
 * session cookie (credentials: "include") and CSRF handling are reused.
 *
 * Note the two booking representations: office staff receive the full record,
 * while an applicant's own responses omit the internal ``notes`` field and the
 * booking officer's identity (``booked_by_name``). The shared
 * ``OfficeAppointment`` type models both by making those fields optional.
 */

import { apiClient } from "@/lib/api";
import type {
  ApplicantOfficeAppointment,
  AppointmentSchedule,
  AppointmentSlot,
  OfficeAppointment,
  OfficeAppointmentStatus,
} from "@/types/appointments-api";
import type { PaginatedResponse } from "@/types/application-api";

/**
 * Filters accepted by GET /api/appointments/ (office staff only). Every field
 * is optional; undefined values are dropped from the query string by the API
 * client so an unset filter sends no parameter at all.
 */
export interface AppointmentListParams {
  status?: OfficeAppointmentStatus;
  application?: number;
  /** Slot date, "YYYY-MM-DD". */
  date?: string;
  booked_by?: number;
  ordering?: "created_at" | "-created_at" | "status" | "-status";
  page?: number;
}

/** The active, effective office schedule, or ``null`` when none is configured. */
export async function getAppointmentSchedule(
  signal?: AbortSignal,
): Promise<AppointmentSchedule | null> {
  return apiClient.request<AppointmentSchedule | null>({
    path: "/appointments/schedule/",
    signal,
  });
}

/**
 * Bookable slots for a specific date. ``date`` is required by the backend
 * (`400` when missing or malformed), so it is always sent.
 */
export async function getAvailableSlots(
  date: string,
  signal?: AbortSignal,
): Promise<AppointmentSlot[]> {
  return apiClient.request<AppointmentSlot[]>({
    path: "/appointments/slots/",
    query: { date },
    signal,
  });
}

/** The authenticated applicant's own bookings (restricted, paginated shape). */
export async function getMyAppointments(
  params: { page?: number } = {},
  signal?: AbortSignal,
): Promise<PaginatedResponse<ApplicantOfficeAppointment>> {
  return apiClient.request<PaginatedResponse<ApplicantOfficeAppointment>>({
    path: "/appointments/mine/",
    query: { page: params.page },
    signal,
  });
}

/** All bookings visible to office staff (full shape, paginated). */
export async function getAllAppointments(
  params: AppointmentListParams = {},
  signal?: AbortSignal,
): Promise<PaginatedResponse<OfficeAppointment>> {
  return apiClient.request<PaginatedResponse<OfficeAppointment>>({
    path: "/appointments/",
    query: {
      status: params.status,
      application: params.application,
      date: params.date,
      booked_by: params.booked_by,
      ordering: params.ordering,
      page: params.page,
    },
    signal,
  });
}

/**
 * A single booking by numeric id. Office staff receive the full record; an
 * applicant retrieving their own booking receives the restricted shape, so the
 * staff-only ``notes`` / ``booked_by_name`` fields are optional on the type.
 */
export async function getAppointmentDetail(
  id: string | number,
  signal?: AbortSignal,
): Promise<OfficeAppointment> {
  return apiClient.request<OfficeAppointment>({
    path: `/appointments/${id}/`,
    signal,
  });
}

// ---------------------------------------------------------------------------
// Mutations
// ---------------------------------------------------------------------------

/**
 * Payload for POST /api/appointments/ (booking). Only these client-controlled
 * fields are accepted; everything else (booked_by, status, slot capacity) is
 * server-derived.
 */
export interface BookAppointmentPayload {
  /** Target slot id (the selected available slot). */
  slot: number;
  /** Application id the booking is for. */
  application: number;
  purpose: string;
  notes?: string;
}

/** Atomically book an eligible application into a bookable slot (201). */
export async function bookAppointment(
  payload: BookAppointmentPayload,
  signal?: AbortSignal,
): Promise<OfficeAppointment> {
  return apiClient.request<OfficeAppointment>({
    method: "POST",
    path: "/appointments/",
    body: {
      slot: payload.slot,
      application: payload.application,
      purpose: payload.purpose,
      ...(payload.notes !== undefined ? { notes: payload.notes } : {}),
    },
    signal,
  });
}

/** Payload for PATCH /api/appointments/{id}/ (reschedule to a new slot). */
export interface RescheduleAppointmentPayload {
  slot: number;
  reason?: string;
}

/** Reschedule a BOOKED appointment to a new slot (200). */
export async function rescheduleAppointment(
  id: string | number,
  payload: RescheduleAppointmentPayload,
  signal?: AbortSignal,
): Promise<OfficeAppointment> {
  return apiClient.request<OfficeAppointment>({
    method: "PATCH",
    path: `/appointments/${id}/`,
    body: {
      slot: payload.slot,
      ...(payload.reason !== undefined ? { reason: payload.reason } : {}),
    },
    signal,
  });
}

/** Cancel a BOOKED appointment, releasing the slot capacity (200). */
export async function cancelAppointment(
  id: string | number,
  reason?: string,
  signal?: AbortSignal,
): Promise<OfficeAppointment> {
  return apiClient.request<OfficeAppointment>({
    method: "POST",
    path: `/appointments/${id}/cancel/`,
    body: reason !== undefined ? { reason } : {},
    signal,
  });
}

/** Mark a BOOKED appointment COMPLETED (office staff only, 200). */
export async function completeAppointment(
  id: string | number,
  signal?: AbortSignal,
): Promise<OfficeAppointment> {
  return apiClient.request<OfficeAppointment>({
    method: "POST",
    path: `/appointments/${id}/complete/`,
    signal,
  });
}

/** Mark a BOOKED appointment NO_SHOW (office staff only, 200). */
export async function markAppointmentNoShow(
  id: string | number,
  signal?: AbortSignal,
): Promise<OfficeAppointment> {
  return apiClient.request<OfficeAppointment>({
    method: "POST",
    path: `/appointments/${id}/no-show/`,
    signal,
  });
}

// ---------------------------------------------------------------------------
// Schedule configuration
// ---------------------------------------------------------------------------

/**
 * Writable schedule fields shared by the create (POST) and update (PATCH)
 * endpoints. Only these client-controlled fields are accepted; ``created_by``,
 * the primary key and the timestamps are server-controlled and ignored.
 */
export interface AppointmentSchedulePayload {
  name: string;
  office_location: string;
  working_days: number[];
  start_time: string;
  end_time: string;
  slot_duration_minutes: number;
  default_capacity: number;
  /** ISO date "YYYY-MM-DD". */
  effective_from: string;
  /** Optional ISO date "YYYY-MM-DD"; null or omitted means open-ended. */
  effective_to?: string | null;
  is_active?: boolean;
}

/**
 * Create a schedule and generate its slots
 * (POST /api/appointments/schedule/, 201). Manager/Administrator only.
 */
export async function createAppointmentSchedule(
  payload: AppointmentSchedulePayload,
  signal?: AbortSignal,
): Promise<AppointmentSchedule> {
  return apiClient.request<AppointmentSchedule>({
    method: "POST",
    path: "/appointments/schedule/",
    body: {
      name: payload.name,
      office_location: payload.office_location,
      working_days: payload.working_days,
      start_time: payload.start_time,
      end_time: payload.end_time,
      slot_duration_minutes: payload.slot_duration_minutes,
      default_capacity: payload.default_capacity,
      effective_from: payload.effective_from,
      effective_to: payload.effective_to ?? null,
      ...(payload.is_active !== undefined ? { is_active: payload.is_active } : {}),
    },
    signal,
  });
}

/**
 * Update a schedule (partial PATCH /api/appointments/schedule/{id}/, 200),
 * preserving existing bookings. Only the supplied fields change; undefined
 * fields are omitted from the request body so the endpoint stays a true partial
 * update. Manager/Administrator only.
 */
export async function updateAppointmentSchedule(
  scheduleId: number,
  payload: Partial<AppointmentSchedulePayload>,
  signal?: AbortSignal,
): Promise<AppointmentSchedule> {
  const body: Record<string, unknown> = {};
  const writable: (keyof AppointmentSchedulePayload)[] = [
    "name",
    "office_location",
    "working_days",
    "start_time",
    "end_time",
    "slot_duration_minutes",
    "default_capacity",
    "effective_from",
    "effective_to",
    "is_active",
  ];
  for (const key of writable) {
    const value = payload[key];
    if (value !== undefined) {
      body[key] = value;
    }
  }
  return apiClient.request<AppointmentSchedule>({
    method: "PATCH",
    path: `/appointments/schedule/${scheduleId}/`,
    body,
    signal,
  });
}
