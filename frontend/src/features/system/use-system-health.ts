import { useQuery } from "@tanstack/react-query";
import { fetchSystemHealth } from "@/services/health";

/** Query keys are centralized per feature area to avoid duplication. */
export const systemHealthQueryKeys = {
  all: ["system", "health"] as const,
};

/**
 * Backend availability status for the overview page. When
 * VITE_API_BASE_URL is unset the API client fails fast with a
 * `not_configured` error, which the UI renders as an explicit state instead
 * of fabricated connectivity.
 */
export function useSystemHealth() {
  return useQuery({
    queryKey: systemHealthQueryKeys.all,
    queryFn: ({ signal }) => fetchSystemHealth(signal),
    enabled: true,
    staleTime: 60_000,
  });
}
