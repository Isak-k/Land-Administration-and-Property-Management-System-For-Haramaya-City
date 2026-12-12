import { QueryClientProvider } from "@tanstack/react-query";
import { render, type RenderOptions } from "@testing-library/react";
import type { PropsWithChildren, ReactElement } from "react";
import { createQueryClient } from "@/lib/query-client";
import { AuthProvider } from "@/auth/auth-provider";
import type { SessionRole } from "@/types/roles";

interface RenderWithProvidersOptions extends Omit<RenderOptions, "wrapper"> {
  /**
   * Preview session role injected into the placeholder auth context, or
   * null for an unauthenticated session (the default).
   */
  authRole?: SessionRole | null;
}

/**
 * Renders a component inside an isolated QueryClientProvider and the
 * placeholder AuthProvider so tests never share cache or session state.
 */
export function renderWithProviders(
  ui: ReactElement,
  { authRole = null, ...options }: RenderWithProvidersOptions = {},
) {
  const queryClient = createQueryClient();

  function Wrapper({ children }: PropsWithChildren) {
    return (
      <QueryClientProvider client={queryClient}>
        <AuthProvider previewRole={authRole}>{children}</AuthProvider>
      </QueryClientProvider>
    );
  }

  return render(ui, { wrapper: Wrapper, ...options });
}

export { render };
