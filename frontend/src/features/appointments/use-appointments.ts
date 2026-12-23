import {
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";
import type {
  ApplicantOfficeAppointment,
  AppointmentSchedule,
  AppointmentSlot,
  OfficeAppointment,
} from "@/types/appointments-api";
import type { PaginatedResponse } from "@/types/application-api";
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
  type AppointmentListParams,
  type AppointmentSchedulePayload,
  type BookAppointmentPayload,
  type RescheduleAppointmentPayload,
} from "@/services/appointments";
import {
  lookupApplications,
  type ApplicationLookupItem,
  type ApplicationLookupParams,
} from "@/services/application-lookup";

/**
 * Appointment query keys. Backed by the live appointment API
 * (docs/API/API_CONTRACT.md §13); filters/pagination are part of the key so a
 * change to a date, filter or page refetches automatically.
 */
export const appointmentQueryKeys = {
  schedule: ["appointments", "schedule"] as const,
  availableSlots: (date?: string) =>
    ["appointments", "slots", date ?? ""] as const,
  myAppointments: (page?: number) =>
    ["appointments", "mine", page ?? 1] as const,
  allAppointments: (params?: AppointmentListParams) =>
    ["appointments", "all", params ?? {}] as const,
  detail: (id: string | number) =>
    ["appointments", "detail", String(id)] as const,
  /** Read-only application lookup for the booking form. */
  applicationOptions: (params?: ApplicationLookupParams) =>
    ["appointments", "application-options", params ?? {}] as const,
};

// Prefix keys used to invalidate every list/slot variant after a mutation.
const APPOINTMENT_LIST_QUERY_KEYS = [
  ["appointments", "mine"],
  ["appointments", "all"],
] as const;
const APPOINTMENT_SLOTS_QUERY_KEY = ["appointments", "slots"] as const;

/**
 * Returns the active, effective office schedule, or ``null`` when the backend
 * reports that no schedule is configured (GET /api/appointments/schedule/).
 */
export function useAppointmentSchedule() {
  return useQuery<AppointmentSchedule | null>({
    queryKey: appointmentQueryKeys.schedule,
    queryFn: ({ signal }) => getAppointmentSchedule(signal),
    staleTime: 120_000,
  });
}

/**
 * Returns bookable slots for the given date (GET /api/appointments/slots/).
 * The endpoint requires a valid ``date``; the query stays disabled until one is
 * selected so no request is issued without it.
 */
export function useAvailableSlots(date?: string) {
  return useQuery<AppointmentSlot[]>({
    queryKey: appointmentQueryKeys.availableSlots(date),
    queryFn: ({ signal }) => getAvailableSlots(date as string, signal),
    enabled: Boolean(date),
    staleTime: 60_000,
  });
}

/**
 * Returns the authenticated applicant's own bookings
 * (GET /api/appointments/mine/, restricted shape, paginated).
 */
export function useMyAppointments(page?: number) {
  return useQuery<PaginatedResponse<ApplicantOfficeAppointment>>({
    queryKey: appointmentQueryKeys.myAppointments(page),
    queryFn: ({ signal }) => getMyAppointments({ page }, signal),
    staleTime: 60_000,
  });
}

/**
 * Returns all bookings visible to office staff
 * (GET /api/appointments/, full shape, paginated, filterable).
 */
export function useAllAppointments(params?: AppointmentListParams) {
  return useQuery<PaginatedResponse<OfficeAppointment>>({
    queryKey: appointmentQueryKeys.allAppointments(params),
    queryFn: ({ signal }) => getAllAppointments(params, signal),
    staleTime: 60_000,
  });
}

/**
 * Returns a single booking by numeric ID (GET /api/appointments/{id}/).
 * Office staff receive the full record; an applicant's own booking uses the
 * restricted shape (``notes`` / ``booked_by_name`` optional).
 */
export function useAppointmentDetail(id: string | number | undefined) {
  return useQuery<OfficeAppointment>({
    queryKey: appointmentQueryKeys.detail(id ?? ""),
    queryFn: ({ signal }) => getAppointmentDetail(id as string | number, signal),
    enabled: id !== undefined && id !== "",
    staleTime: 60_000,
  });
}

/**
 * Read-only application options for the booking form (GET /api/applications/).
 * An applicant receives only the applications the backend scopes to them;
 * office staff see the queue and can narrow it with ``search``. ``enabled``
 * lets a staff search box withhold the request until there is a term.
 */
export function useApplicationOptions(
  params: ApplicationLookupParams = {},
  enabled = true,
) {
  return useQuery<PaginatedResponse<ApplicationLookupItem>>({
    queryKey: appointmentQueryKeys.applicationOptions(params),
    queryFn: ({ signal }) => lookupApplications(params, signal),
    enabled,
    staleTime: 60_000,
  });
}

// ---------------------------------------------------------------------------
// Mutations
// ---------------------------------------------------------------------------

/** Invalidate every applicant/staff list variant (any page/filter). */
function invalidateAppointmentLists(queryClient: QueryClient) {
  for (const key of APPOINTMENT_LIST_QUERY_KEYS) {
    void queryClient.invalidateQueries({ queryKey: key });
  }
}

/** Invalidate the bookable-slot lookups (capacity changed after booking). */
function invalidateAvailableSlots(queryClient: QueryClient) {
  void queryClient.invalidateQueries({ queryKey: APPOINTMENT_SLOTS_QUERY_KEY });
}

function invalidateAppointmentDetail(
  queryClient: QueryClient,
  id: string | number,
) {
  void queryClient.invalidateQueries({
    queryKey: appointmentQueryKeys.detail(id),
  });
}

/** Invalidate the active-schedule lookup (schedule config changed). */
function invalidateSchedule(queryClient: QueryClient) {
  void queryClient.invalidateQueries({
    queryKey: appointmentQueryKeys.schedule,
  });
}

/**
 * Book an eligible application into a bookable slot
 * (POST /api/appointments/). On success the applicant/staff lists and the
 * available-slot lookups are refetched (capacity and bookings changed).
 */
export function useBookAppointment() {
  const queryClient = useQueryClient();
  return useMutation<OfficeAppointment, Error, BookAppointmentPayload>({
    mutationFn: (payload) => bookAppointment(payload),
    onSuccess: () => {
      invalidateAppointmentLists(queryClient);
      invalidateAvailableSlots(queryClient);
    },
  });
}

/** Variables for {@link useRescheduleAppointment}. */
export interface RescheduleAppointmentVariables
  extends RescheduleAppointmentPayload {
  id: string | number;
}

/**
 * Reschedule a BOOKED appointment (PATCH /api/appointments/{id}/). On success
 * the detail, lists and slot capacities are refetched.
 */
export function useRescheduleAppointment() {
  const queryClient = useQueryClient();
  return useMutation<OfficeAppointment, Error, RescheduleAppointmentVariables>({
    mutationFn: ({ id, slot, reason }) =>
      rescheduleAppointment(id, { slot, reason }),
    onSuccess: (_data, variables) => {
      invalidateAppointmentDetail(queryClient, variables.id);
      invalidateAppointmentLists(queryClient);
      invalidateAvailableSlots(queryClient);
    },
  });
}

/** Variables for {@link useCancelAppointment}. */
export interface CancelAppointmentVariables {
  id: string | number;
  reason?: string;
}

/**
 * Cancel a BOOKED appointment (POST /api/appointments/{id}/cancel/), releasing
 * the slot capacity. On success the detail, lists and slot capacities refresh.
 */
export function useCancelAppointment() {
  const queryClient = useQueryClient();
  return useMutation<OfficeAppointment, Error, CancelAppointmentVariables>({
    mutationFn: ({ id, reason }) => cancelAppointment(id, reason),
    onSuccess: (_data, variables) => {
      invalidateAppointmentDetail(queryClient, variables.id);
      invalidateAppointmentLists(queryClient);
      invalidateAvailableSlots(queryClient);
    },
  });
}

/**
 * Mark a BOOKED appointment COMPLETED (POST /api/appointments/{id}/complete/,
 * office staff only). Capacity is unchanged, so only the detail and lists
 * refresh.
 */
export function useCompleteAppointment() {
  const queryClient = useQueryClient();
  return useMutation<OfficeAppointment, Error, { id: string | number }>({
    mutationFn: ({ id }) => completeAppointment(id),
    onSuccess: (_data, variables) => {
      invalidateAppointmentDetail(queryClient, variables.id);
      invalidateAppointmentLists(queryClient);
    },
  });
}

/**
 * Mark a BOOKED appointment NO_SHOW (POST /api/appointments/{id}/no-show/,
 * office staff only). Capacity is unchanged, so only the detail and lists
 * refresh.
 */
export function useMarkNoShowAppointment() {
  const queryClient = useQueryClient();
  return useMutation<OfficeAppointment, Error, { id: string | number }>({
    mutationFn: ({ id }) => markAppointmentNoShow(id),
    onSuccess: (_data, variables) => {
      invalidateAppointmentDetail(queryClient, variables.id);
      invalidateAppointmentLists(queryClient);
    },
  });
}

/**
 * Create a schedule and generate its slots
 * (POST /api/appointments/schedule/, Manager/Administrator only). On success
 * the active-schedule lookup and the bookable-slot lookups are refetched,
 * since the new schedule changes which slots exist.
 */
export function useCreateAppointmentSchedule() {
  const queryClient = useQueryClient();
  return useMutation<AppointmentSchedule, Error, AppointmentSchedulePayload>({
    mutationFn: (payload) => createAppointmentSchedule(payload),
    onSuccess: () => {
      invalidateSchedule(queryClient);
      invalidateAvailableSlots(queryClient);
    },
  });
}

/** Variables for {@link useUpdateAppointmentSchedule}. */
export interface UpdateAppointmentScheduleVariables
  extends Partial<AppointmentSchedulePayload> {
  scheduleId: number;
}

/**
 * Update a schedule (partial PATCH /api/appointments/schedule/{id}/,
 * Manager/Administrator only), preserving existing bookings. On success the
 * active-schedule lookup and the bookable-slot lookups are refetched, since a
 * change to times, working days or capacity changes the generated slots.
 */
export function useUpdateAppointmentSchedule() {
  const queryClient = useQueryClient();
  return useMutation<
    AppointmentSchedule,
    Error,
    UpdateAppointmentScheduleVariables
  >({
    mutationFn: ({ scheduleId, ...payload }) =>
      updateAppointmentSchedule(scheduleId, payload),
    onSuccess: () => {
      invalidateSchedule(queryClient);
      invalidateAvailableSlots(queryClient);
    },
  });
}
