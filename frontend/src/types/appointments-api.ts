/**
 * API-layer types for office appointments.
 *
 * Confirmed by docs/API/API_CONTRACT.md §13 (Appointment management APIs).
 * Every field matches the read serializers in
 * apps/appointments/serializers.py. Note the two booking representations:
 * office staff receive the full record, while an applicant's own responses
 * (list/retrieve/mine) omit the internal ``notes`` field and the booking
 * officer's identity (``booked_by_name``) — see ``ApplicantOfficeAppointment``.
 */

/** Weekday number, Monday=0 … Sunday=6, matching Python date.weekday(). */
export type WeekdayNumber = 0 | 1 | 2 | 3 | 4 | 5 | 6;

export const WEEKDAY_LABELS: Readonly<Record<WeekdayNumber, string>> = {
  0: "Monday",
  1: "Tuesday",
  2: "Wednesday",
  3: "Thursday",
  4: "Friday",
  5: "Saturday",
  6: "Sunday",
};

/** Backend AppointmentSchedule — manager-configured office timetable. */
export interface AppointmentSchedule {
  id: number;
  name: string;
  office_location: string;
  working_days: WeekdayNumber[];
  start_time: string;   // "HH:MM" or "HH:MM:SS"
  end_time: string;
  slot_duration_minutes: number;
  default_capacity: number;
  effective_from: string; // ISO date "YYYY-MM-DD"
  effective_to: string | null;
  is_active: boolean;
  created_at: string;
}

/** Backend AppointmentSlot — one bookable window generated from a schedule. */
export interface AppointmentSlot {
  id: number;
  schedule_id: number;
  schedule_name: string;
  date: string;         // "YYYY-MM-DD"
  start_time: string;   // "HH:MM"
  end_time: string;
  capacity: number;
  booked_count: number;
  remaining_capacity: number;
}

/** Backend OfficeAppointmentStatus choices. */
export type OfficeAppointmentStatus = "BOOKED" | "COMPLETED" | "CANCELLED" | "NO_SHOW";

export const OFFICE_APPOINTMENT_STATUS_LABELS: Readonly<
  Record<OfficeAppointmentStatus, string>
> = {
  BOOKED: "Booked",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
  NO_SHOW: "No show",
};

/** Backend OfficeAppointment — a booking against a slot. */
export interface OfficeAppointment {
  id: number;
  slot: AppointmentSlot;
  application_id: number;
  application_reference: string;
  primary_applicant_name: string | null;
  purpose: string;
  status: OfficeAppointmentStatus;
  created_at: string;
  /**
   * Booking officer's display name. Present on office-staff responses only;
   * absent on an applicant's own restricted responses.
   */
  booked_by_name?: string | null;
  /**
   * Internal office notes. Present on office-staff responses only; absent on an
   * applicant's own restricted responses.
   */
  notes?: string;
}

/**
 * Restricted booking representation returned to an applicant (their own
 * list/retrieve/mine responses). Deliberately never carries the internal
 * ``notes`` field or the booking officer's identity.
 */
export type ApplicantOfficeAppointment = Omit<
  OfficeAppointment,
  "booked_by_name" | "notes"
>;
