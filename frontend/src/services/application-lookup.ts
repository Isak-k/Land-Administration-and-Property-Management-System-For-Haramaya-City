/**
 * Read-only application lookup used by appointment booking.
 *
 * Booking (POST /api/appointments/) requires an `application` id. This module
 * exposes the minimal read of GET /api/applications/ needed to choose one:
 * office staff can search the whole queue by reference, while an applicant sees
 * only the applications the backend scopes to them. It intentionally does NOT
 * touch the applications feature module — only this narrow read is added, and
 * only the fields the appointment booking form needs are typed.
 *
 * GET /api/applications/ is paginated and role-scoped server-side
 * (apps/applications/views.py); response fields mirror ApplicationSerializer.
 */

import { apiClient } from "@/lib/api";
import type {
  ApplicationStatus,
  PaginatedResponse,
} from "@/types/application-api";
import { TERMINAL_STATUSES } from "@/types/application-api";

/** The subset of ApplicationSerializer the booking form needs. */
export interface ApplicationLookupItem {
  id: number;
  reference_number: string;
  status: ApplicationStatus;
  status_display: string;
  application_type: {
    id: number;
    name: string;
    code: string;
    requires_survey: boolean;
  };
}

/** Filters accepted by GET /api/applications/ (both optional). */
export interface ApplicationLookupParams {
  /** DRF SearchFilter term, matched against the reference number. */
  search?: string;
  status?: ApplicationStatus;
}

/**
 * Mirrors the backend booking rule
 * (`apps.appointments.permissions.is_bookable_application`): only submitted,
 * non-terminal applications are eligible — drafts have not entered the
 * workflow and terminal states (rejected/completed/withdrawn) are closed.
 */
export function isBookableApplicationStatus(status: ApplicationStatus): boolean {
  if (status === "DRAFT") {
    return false;
  }
  return !TERMINAL_STATUSES.includes(status);
}

/**
 * Look up applications via GET /api/applications/. An applicant's response is
 * already scoped to applications they own; office staff see the whole queue.
 */
export async function lookupApplications(
  params: ApplicationLookupParams = {},
  signal?: AbortSignal,
): Promise<PaginatedResponse<ApplicationLookupItem>> {
  return apiClient.request<PaginatedResponse<ApplicationLookupItem>>({
    path: "/applications/",
    query: { search: params.search, status: params.status },
    signal,
  });
}
