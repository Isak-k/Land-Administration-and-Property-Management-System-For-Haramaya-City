import { QueryClient } from "@tanstack/react-query";

/**
 * Shared QueryClient. A single instance is created per app boot and provided
 * via AppProviders; tests create isolated instances in test-utils.
 */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: 1,
        staleTime: 30_000,
        refetchOnWindowFocus: false,
      },
    },
  });
}
