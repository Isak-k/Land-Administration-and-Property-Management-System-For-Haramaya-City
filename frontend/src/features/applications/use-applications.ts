import { useQuery } from "@tanstack/react-query";
import type { ApplicationListItem, PaginatedResponse } from "@/types/application-api";
import {
  MOCK_APPLICATION_LIST,
  MOCK_MANAGER_QUEUE,
  MOCK_OFFICER_QUEUE,
  simulateDelay,
} from "@/services/dev/applications.mock";

/**
 * Application list query keys.
 *
 * Keys include a "mock" segment to distinguish dev-mock queries from future
 * real API queries. When the backend endpoint exists, replace the query
 * function with an apiClient.request() call and remove the "mock" segment.
 */
export const applicationQueryKeys = {
  myList: ["applications", "mock", "my"] as const,
  officerQueue: ["applications", "mock", "officer-queue"] as const,
  managerQueue: ["applications", "mock", "manager-queue"] as const,
  detail: (id: string | number) =>
    ["applications", "mock", "detail", String(id)] as const,
};

/**
 * Returns the authenticated applicant's own applications.
 *
 * MOCK: Uses dev-only fixture data. No API call is made.
 * Replace the queryFn with:
 *   apiClient.request<PaginatedResponse<ApplicationListItem>>({
 *     path: "/applications/",
 *     query: { channel: "ONLINE" },
 *     signal,
 *   })
 * when GET /api/applications/ is in the agreed contract.
 */
export function useMyApplications() {
  return useQuery<PaginatedResponse<ApplicationListItem>>({
    queryKey: applicationQueryKeys.myList,
    queryFn: () => simulateDelay(MOCK_APPLICATION_LIST),
    staleTime: 60_000,
  });
}

/**
 * Returns the Registration Officer's application review queue.
 *
 * MOCK: Uses dev-only fixture data targeting SUBMITTED status.
 * Replace with a real endpoint call filtered by status/assignment.
 */
export function useOfficerQueue() {
  return useQuery<PaginatedResponse<ApplicationListItem>>({
    queryKey: applicationQueryKeys.officerQueue,
    queryFn: () => simulateDelay(MOCK_OFFICER_QUEUE),
    staleTime: 60_000,
  });
}

/**
 * Returns the Manager's application decision queue.
 *
 * MOCK: Uses dev-only fixture data targeting UNDER_REVIEW status.
 * Replace with a real endpoint call filtered by status.
 */
export function useManagerQueue() {
  return useQuery<PaginatedResponse<ApplicationListItem>>({
    queryKey: applicationQueryKeys.managerQueue,
    queryFn: () => simulateDelay(MOCK_MANAGER_QUEUE),
    staleTime: 60_000,
  });
}
