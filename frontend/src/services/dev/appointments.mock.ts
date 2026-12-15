/**
 * DEVELOPMENT MOCK DATA — Appointments
 *
 * Fixture data used while no backend appointment endpoints exist. Used only
 * by dev-aware hooks. Every consumer shows a MockDataNotice.
 *
 * Rules:
 * - Never import from production API-call paths.
 * - Remove each call site and replace with apiClient.request() when the
 *   agreed endpoint is added to docs/API/API_CONTRACT.md.
 */

import type {
  AppointmentSchedule,
  AppointmentSlot,
  OfficeAppointment,
} from "@/types/appointments-api";
import type { PaginatedResponse } from "@/types/application-api";
import { simulateDelay } from "@/services/dev/applications.mock";

export const MOCK_SCHEDULE: AppointmentSchedule = {
  id: 1,
  name: "Haramaya Land Office — Main schedule",
  office_location: "Haramaya City Land Administration Office, Main Campus",
  working_days: [0, 1, 2, 3, 4],   // Mon–Fri
  start_time: "08:30",
  end_time: "16:30",
  slot_duration_minutes: 30,
  default_capacity: 3,
  effective_from: "2026-01-01",
  effective_to: null,
  is_active: true,
  created_at: "2026-01-01T07:00:00Z",
};

export const MOCK_AVAILABLE_SLOTS: AppointmentSlot[] = [
  {
    id: 1,
    schedule_id: 1,
    schedule_name: "Haramaya Land Office — Main schedule",
    date: "2026-12-15",
    start_time: "08:30",
    end_time: "09:00",
    capacity: 3,
    booked_count: 1,
    remaining_capacity: 2,
  },
  {
    id: 2,
    schedule_id: 1,
    schedule_name: "Haramaya Land Office — Main schedule",
    date: "2026-12-15",
    start_time: "09:00",
    end_time: "09:30",
    capacity: 3,
    booked_count: 3,
    remaining_capacity: 0,
  },
  {
    id: 3,
    schedule_id: 1,
    schedule_name: "Haramaya Land Office — Main schedule",
    date: "2026-12-15",
    start_time: "09:30",
    end_time: "10:00",
    capacity: 3,
    booked_count: 2,
    remaining_capacity: 1,
  },
  {
    id: 4,
    schedule_id: 1,
    schedule_name: "Haramaya Land Office — Main schedule",
    date: "2026-12-16",
    start_time: "08:30",
    end_time: "09:00",
    capacity: 3,
    booked_count: 0,
    remaining_capacity: 3,
  },
  {
    id: 5,
    schedule_id: 1,
    schedule_name: "Haramaya Land Office — Main schedule",
    date: "2026-12-16",
    start_time: "09:00",
    end_time: "09:30",
    capacity: 3,
    booked_count: 2,
    remaining_capacity: 1,
  },
];

export const MOCK_MY_APPOINTMENTS: PaginatedResponse<OfficeAppointment> = {
  count: 1,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      slot: MOCK_AVAILABLE_SLOTS[0],
      application_id: 3,
      application_reference: "APP-2026-I9J0K1L2",
      primary_applicant_name: "Lema Tesfaye",
      booked_by_name: null,
      purpose: "Document verification",
      status: "BOOKED",
      notes: "",
      created_at: "2026-12-10T09:00:00Z",
    },
  ],
};

export const MOCK_ALL_APPOINTMENTS: PaginatedResponse<OfficeAppointment> = {
  count: 2,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      slot: MOCK_AVAILABLE_SLOTS[0],
      application_id: 3,
      application_reference: "APP-2026-I9J0K1L2",
      primary_applicant_name: "Lema Tesfaye",
      booked_by_name: null,
      purpose: "Document verification",
      status: "BOOKED",
      notes: "",
      created_at: "2026-12-10T09:00:00Z",
    },
    {
      id: 2,
      slot: MOCK_AVAILABLE_SLOTS[2],
      application_id: 1,
      application_reference: "APP-2026-A1B2C3D4",
      primary_applicant_name: "Musa Ibrahim",
      booked_by_name: "Fatima Hassen",
      purpose: "Walk-in document submission",
      status: "BOOKED",
      notes: "",
      created_at: "2026-12-11T14:30:00Z",
    },
  ],
};

export {
  simulateDelay,
};
