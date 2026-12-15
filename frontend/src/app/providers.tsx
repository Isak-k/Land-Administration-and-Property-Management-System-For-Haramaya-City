import { useState, type PropsWithChildren } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { createQueryClient } from "@/lib/query-client";
import { AuthProvider } from "@/auth/auth-provider";

/**
 * Application-wide providers. The QueryClient is created once per app boot
 * so cache state persists across route changes. AuthProvider carries the
 * Phase 2A placeholder session state (development role preview) until the
 * agreed authentication contract replaces it with real session handling.
 */
export function AppProviders({ children }: PropsWithChildren) {
  const [queryClient] = useState(() => createQueryClient());

  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>{children}</AuthProvider>
    </QueryClientProvider>
  );
}
