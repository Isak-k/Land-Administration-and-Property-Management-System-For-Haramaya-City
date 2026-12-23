import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import { apiClient, ApiError } from "@/lib/api";
import { getMe, login as loginRequest, logout as logoutRequest } from "@/services/auth";
import { isRoleCode, type RoleCode, type SessionRole } from "@/types/roles";
import { sessionRoleFromProfile, type UserProfile } from "@/types/auth";
import { AuthContext, type AuthContextValue, type AuthStatus } from "@/auth/auth-context";

/** Resolved session state held by the provider. */
export interface AuthSessionSeed {
  status: AuthStatus;
  user: UserProfile | null;
  role: SessionRole | null;
}

const SIGNED_OUT: AuthSessionSeed = {
  status: "unauthenticated",
  user: null,
  role: null,
};

/**
 * True for DRF's "no credentials supplied" response.
 *
 * The backend uses SessionAuthentication, which does not advertise a
 * WWW-Authenticate challenge; DRF therefore answers an unauthenticated request
 * with **403** and ``{"detail": "Authentication credentials were not
 * provided."}`` instead of 401. This is consulted ONLY for the initial
 * GET /api/auth/me/ probe so the app can settle as unauthenticated.
 *
 * It must never be used to sign an established user out: an ordinary 403 on
 * any other endpoint is a permission error for an authenticated caller, not a
 * missing session (see the 401-only handler in lib/api/client.ts).
 */
export function isMissingAuthentication(error: unknown): boolean {
  if (!(error instanceof ApiError) || error.status !== 403) {
    return false;
  }
  const details = error.details;
  if (typeof details === "object" && details !== null) {
    const detail = (details as Record<string, unknown>).detail;
    if (typeof detail === "string") {
      return /credentials were not provided/i.test(detail);
    }
  }
  return false;
}

/** Resolves the initial session probe; never rejects, always yields a seed. */
function resolveInitialSession(): Promise<AuthSessionSeed> {
  return getMe()
    .then((profile) => ({
      status: "authenticated" as const,
      user: profile,
      role: sessionRoleFromProfile(profile),
    }))
    .catch((error: unknown) => {
      // The probe must always settle: a missing session (401 or the 403 above)
      // and any transport/server failure both resolve to unauthenticated so the
      // UI never remains stuck on its loading state.
      if (
        import.meta.env.DEV &&
        !isMissingAuthentication(error) &&
        !(error instanceof ApiError && error.code === "unauthorized")
      ) {
        console.warn("[auth] initial session probe failed:", error);
      }
      return SIGNED_OUT;
    });
}

interface AuthProviderProps extends PropsWithChildren {
  /**
   * Test/dev-only: a pre-resolved session that skips the initial /me request.
   * ``undefined`` (the default) enables real session bootstrap; ``null`` means
   * "resolved and signed out".
   */
  initialSession?: AuthSessionSeed | null;
  /** Dev/test-only preview role; seeds an authenticated preview session. */
  previewRole?: SessionRole | null;
}

function resolveSeed(
  initialSession: AuthSessionSeed | null | undefined,
  previewRole: SessionRole | null | undefined,
): AuthSessionSeed {
  if (initialSession !== undefined) {
    return initialSession ?? SIGNED_OUT;
  }
  if (previewRole !== undefined && previewRole !== null) {
    return { status: "authenticated", user: null, role: previewRole };
  }
  return { status: "loading", user: null, role: null };
}

/**
 * Provides real backend session state.
 *
 * - Boots by calling GET /api/auth/me/ once; success hydrates the user and
 *   role, a missing session (401, or DRF's 403 "credentials were not
 *   provided") resolves to unauthenticated.
 * - Registers a single 401 handler on the API client so a session that becomes
 *   invalid mid-use clears local state (400/403/500 never do).
 * - The role preview is development-only and is never treated as a backend
 *   session.
 */
export function AuthProvider({ children, initialSession, previewRole }: AuthProviderProps) {
  const [session, setSession] = useState<AuthSessionSeed>(() =>
    resolveSeed(initialSession, previewRole),
  );

  // A seeded session (tests/dev preview) must not trigger the bootstrap fetch.
  const seeded = initialSession !== undefined || (previewRole !== undefined && previewRole !== null);

  // A single in-flight bootstrap promise, shared across effect runs. React
  // StrictMode mounts effects twice in development; storing the promise in a
  // ref means the second run subscribes to the same request instead of issuing
  // a duplicate, and (crucially) can still apply the result. Gating the result
  // behind the first run's cleanup flag would discard it and leave the app
  // stuck on the loading state.
  const bootstrapRef = useRef<Promise<AuthSessionSeed> | null>(null);

  useEffect(() => {
    if (seeded) {
      return;
    }

    let active = true;
    bootstrapRef.current ??= resolveInitialSession();

    bootstrapRef.current.then((next) => {
      if (active) {
        setSession(next);
      }
    });

    return () => {
      active = false;
    };
  }, [seeded]);

  // Centralised unauthorized handling: invalidate a live session on a genuine
  // 401 without navigating (route guards own redirection, avoiding loops).
  useEffect(() => {
    apiClient.setOnUnauthorized(() => {
      setSession((previous) =>
        previous.status === "authenticated" ? SIGNED_OUT : previous,
      );
    });
    return () => apiClient.setOnUnauthorized(null);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const profile = await loginRequest(email, password);
    // State changes only after the backend confirms the credentials.
    setSession({
      status: "authenticated",
      user: profile,
      role: sessionRoleFromProfile(profile),
    });
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutRequest();
    } catch {
      // Network/server failure must not leave stale authenticated UI.
    }
    setSession(SIGNED_OUT);
  }, []);

  const enterRolePreview = useCallback((next: RoleCode) => {
    if (!import.meta.env.DEV) {
      return;
    }
    setSession({
      status: "authenticated",
      user: null,
      role: isRoleCode(next) ? next : "UNKNOWN",
    });
  }, []);

  const exitRolePreview = useCallback(() => {
    setSession(SIGNED_OUT);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      status: session.status,
      user: session.user,
      role: session.role,
      authenticated: session.status === "authenticated",
      login,
      logout,
      enterRolePreview,
      exitRolePreview,
    }),
    [session, login, logout, enterRolePreview, exitRolePreview],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
