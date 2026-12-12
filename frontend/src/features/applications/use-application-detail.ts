import { useQuery } from "@tanstack/react-query";
import type { ApplicationDetail } from "@/types/application-api";
import {
  MOCK_DETAILS,
  simulateDelay,
} from "@/services/dev/applications.mock";
import { applicationQueryKeys } from "@/features/applications/use-applications";

/**
 * Returns the full detail for a single application by numeric ID.
 *
 * MOCK: Uses dev-only fixture data keyed by numeric ID.
 * Replace the queryFn with:
 *   apiClient.request<ApplicationDetail>({
 *     path: `/applications/${id}/`,
 *     signal,
 *   })
 * when GET /api/applications/{id}/ is in the agreed contract.
 */
export function useApplicationDetail(id: string | number | undefined) {
  return useQuery<ApplicationDetail>({
    queryKey: applicationQueryKeys.detail(id ?? ""),
    queryFn: () => {
      const numericId = Number(id);
      const data = MOCK_DETAILS[numericId];
      if (!data) {
        return Promise.reject(new Error(`Application ${String(id)} not found in mock data.`));
      }
      return simulateDelay(data);
    },
    enabled: id !== undefined && id !== "",
    staleTime: 60_000,
  });
}
