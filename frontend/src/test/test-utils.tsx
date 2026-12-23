import { QueryClientProvider } from "@tanstack/react-query";
import { render, type RenderOptions } from "@testing-library/react";
import type { PropsWithChildren, ReactElement } from "react";
import { createQueryClient } from "@/lib/query-client";
import { AuthProvider, type AuthSessionSeed } from "@/auth/auth-provider";
import type { SessionRole } from "@/types/roles";
import type { UserProfile } from "@/types/auth";

interface RenderWithProvidersOptions extends Omit<RenderOptions, "wrapper"> {
  /**
   * Session role to seed into the auth context, or null for an unauthenticated
   * session (the default). This resolves the session synchronously so tests
   * never trigger the real GET /api/auth/me/ bootstrap request.
   */
  authRole?: SessionRole | null;
  /** Optional profile to attach to a seeded authenticated session. */
  authUser?: UserProfile | null;
  /** Explicit session seed that overrides ``authRole``/``authUser``. */
  initialSession?: AuthSessionSeed | null;
}

/**
 * Renders a component inside an isolated QueryClientProvider and a seeded
 * AuthProvider so tests never share cache or session state and never perform
 * network bootstrap requests.
 */
export function renderWithProviders(
  ui: ReactElement,
  {
    authRole = null,
    authUser = null,
    initialSession,
    ...options
  }: RenderWithProvidersOptions = {},
) {
  const queryClient = createQueryClient();

  const seed: AuthSessionSeed | null =
    initialSession !== undefined
      ? initialSession
      : authRole === null
        ? { status: "unauthenticated", user: null, role: null }
        : { status: "authenticated", user: authUser, role: authRole };

  function Wrapper({ children }: PropsWithChildren) {
    return (
      <QueryClientProvider client={queryClient}>
        <AuthProvider initialSession={seed}>{children}</AuthProvider>
      </QueryClientProvider>
    );
  }

  return render(ui, { wrapper: Wrapper, ...options });
}

export { render };
