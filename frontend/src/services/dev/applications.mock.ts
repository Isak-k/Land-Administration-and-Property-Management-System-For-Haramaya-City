/**
 * DEVELOPMENT MOCK DATA — Applications
 *
 * This module contains clearly labeled fixture data used while the agreed
 * backend API endpoint for applications does not yet exist. It is used
 * ONLY by dev-aware hooks (useApplications, useApplicationDetail) which
 * clearly label their output as mock data in the UI.
 *
 * Rules:
 * - Never import this module from production code paths that call real APIs.
 * - Every consumer must visibly label mock content in the UI.
 * - Replace each call site with a real API call once the contract lands.
 */

import type {
  ApplicationDetail,
  ApplicationListItem,
  PaginatedResponse,
} from "@/types/application-api";

export const MOCK_APPLICATION_LIST: PaginatedResponse<ApplicationListItem> = {
  count: 3,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      reference_number: "APP-2026-A1B2C3D4",
      application_type_name: "Land registration",
      application_type_code: "LAND_REGISTRATION",
      channel: "ONLINE",
      status: "UNDER_REVIEW",
      submitted_at: "2026-10-15T09:30:00Z",
      created_at: "2026-10-14T14:00:00Z",
      primary_applicant_name: "Musa Ibrahim",
    },
    {
      id: 2,
      reference_number: "APP-2026-E5F6G7H8",
      application_type_name: "Ownership transfer",
      application_type_code: "OWNERSHIP_TRANSFER",
      channel: "WALK_IN",
      status: "RETURNED_FOR_CORRECTION",
      submitted_at: "2026-10-10T11:00:00Z",
      created_at: "2026-10-10T10:45:00Z",
      primary_applicant_name: "Amina Bekele",
    },
    {
      id: 3,
      reference_number: "APP-2026-I9J0K1L2",
      application_type_name: "Mortgage registration",
      application_type_code: "MORTGAGE",
      channel: "ONLINE",
      status: "SUBMITTED",
      submitted_at: "2026-11-01T08:15:00Z",
      created_at: "2026-10-31T17:30:00Z",
      primary_applicant_name: "Lema Tesfaye",
    },
  ],
};

export const MOCK_OFFICER_QUEUE: PaginatedResponse<ApplicationListItem> = {
  count: 2,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      reference_number: "APP-2026-A1B2C3D4",
      application_type_name: "Land registration",
      application_type_code: "LAND_REGISTRATION",
      channel: "ONLINE",
      status: "SUBMITTED",
      submitted_at: "2026-10-15T09:30:00Z",
      created_at: "2026-10-14T14:00:00Z",
      primary_applicant_name: "Musa Ibrahim",
    },
    {
      id: 3,
      reference_number: "APP-2026-I9J0K1L2",
      application_type_name: "Mortgage registration",
      application_type_code: "MORTGAGE",
      channel: "WALK_IN",
      status: "SUBMITTED",
      submitted_at: "2026-11-01T08:15:00Z",
      created_at: "2026-10-31T17:30:00Z",
      primary_applicant_name: "Lema Tesfaye",
    },
  ],
};

export const MOCK_MANAGER_QUEUE: PaginatedResponse<ApplicationListItem> = {
  count: 1,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      reference_number: "APP-2026-A1B2C3D4",
      application_type_name: "Land registration",
      application_type_code: "LAND_REGISTRATION",
      channel: "ONLINE",
      status: "UNDER_REVIEW",
      submitted_at: "2026-10-15T09:30:00Z",
      created_at: "2026-10-14T14:00:00Z",
      primary_applicant_name: "Musa Ibrahim",
    },
  ],
};

const MOCK_DETAIL_BASE: Omit<ApplicationDetail, "id" | "reference_number" | "status" | "primary_applicant_name"> = {
  application_type_name: "Land registration",
  application_type_code: "LAND_REGISTRATION",
  channel: "ONLINE",
  submitted_at: "2026-10-15T09:30:00Z",
  created_at: "2026-10-14T14:00:00Z",
  decision_reason: "",
  notes: "",
  created_by_name: null,
  participants: [
    {
      id: 1,
      person: {
        id: 10,
        full_name: "Musa Ibrahim",
        national_id: "ETH-123456",
        phone: "+251912345678",
        email: "musa@example.com",
        sex: "MALE",
        date_of_birth: "1988-04-20",
        address: "Kebele 03, Haramaya",
      },
      participant_role: "APPLICANT",
      is_primary: true,
      remarks: "",
    },
  ],
  documents: [
    {
      id: 1,
      title: "National ID",
      original_filename: "national_id.pdf",
      content_type: "application/pdf",
      size_bytes: 102400,
      requirement_name: "National ID card",
      verification_status: "PENDING",
      original_seen: false,
      verified_by_name: null,
      verified_at: null,
      remarks: "",
    },
    {
      id: 2,
      title: "Land sketch",
      original_filename: "land_sketch.png",
      content_type: "image/png",
      size_bytes: 204800,
      requirement_name: "Land location sketch",
      verification_status: "VERIFIED",
      original_seen: true,
      verified_by_name: "Fatima Hassen",
      verified_at: "2026-10-16T10:15:00Z",
      remarks: "Original inspected and confirmed.",
    },
  ],
};

export const MOCK_DETAILS: Record<number, ApplicationDetail> = {
  1: {
    ...MOCK_DETAIL_BASE,
    id: 1,
    reference_number: "APP-2026-A1B2C3D4",
    status: "UNDER_REVIEW",
    primary_applicant_name: "Musa Ibrahim",
  },
  2: {
    ...MOCK_DETAIL_BASE,
    id: 2,
    reference_number: "APP-2026-E5F6G7H8",
    application_type_name: "Ownership transfer",
    application_type_code: "OWNERSHIP_TRANSFER",
    status: "RETURNED_FOR_CORRECTION",
    primary_applicant_name: "Amina Bekele",
    decision_reason:
      "The national ID document submitted is not legible. Please resubmit a clear copy.",
    participants: [
      {
        id: 2,
        person: {
          id: 11,
          full_name: "Amina Bekele",
          national_id: "ETH-654321",
          phone: "+251987654321",
          email: "amina@example.com",
          sex: "FEMALE",
          date_of_birth: "1992-07-14",
          address: "Kebele 05, Haramaya",
        },
        participant_role: "APPLICANT",
        is_primary: true,
        remarks: "",
      },
    ],
    documents: [
      {
        id: 3,
        title: "National ID",
        original_filename: "id_scan.jpg",
        content_type: "image/jpeg",
        size_bytes: 51200,
        requirement_name: "National ID card",
        verification_status: "REJECTED",
        original_seen: false,
        verified_by_name: "Fatima Hassen",
        verified_at: "2026-10-11T09:00:00Z",
        remarks: "Image too blurry to read.",
      },
    ],
  },
  3: {
    ...MOCK_DETAIL_BASE,
    id: 3,
    reference_number: "APP-2026-I9J0K1L2",
    application_type_name: "Mortgage registration",
    application_type_code: "MORTGAGE",
    channel: "WALK_IN",
    status: "SUBMITTED",
    primary_applicant_name: "Lema Tesfaye",
    participants: [
      {
        id: 3,
        person: {
          id: 12,
          full_name: "Lema Tesfaye",
          national_id: null,
          phone: "+251934567890",
          email: "",
          sex: "MALE",
          date_of_birth: null,
          address: "Kebele 01, Haramaya",
        },
        participant_role: "APPLICANT",
        is_primary: true,
        remarks: "",
      },
    ],
  },
};

/** Simulate a network delay, like a real query would have. */
export function simulateDelay<T>(data: T, ms = 300): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(data), ms));
}
