import { createContext } from "react";
import type { RoleCode, SessionRole } from "@/types/roles";
import type { UserProfile } from "@/types/auth";

/**
 * Authentication context.
 *
 * Carries the real backend session state plus a development-only role preview
 * for inspecting dashboards without credentials. The backend remains the
 * authorization boundary; this context only shapes navigation and feedback.
 */

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

export interface AuthContextValue {
  /** "loading" while the initial GET /api/auth/me/ is in flight. */
  readonly status: AuthStatus;
  /** The authenticated user's profile, or null when signed out / preview-only. */
  readonly user: UserProfile | null;
  /** Recognised session role, "UNKNOWN" for unrecognised codes, or null. */
  readonly role: SessionRole | null;
  /** True only while a real backend session or a dev preview is active. */
  readonly authenticated: boolean;
  /** Signs in against the backend; updates state only on success. */
  login(email: string, password: string): Promise<void>;
  /** Ends the session and clears local state regardless of network outcome. */
  logout(): Promise<void>;
  /** Development-only: adopt a provisional role to preview layouts. */
  enterRolePreview(role: RoleCode): void;
  /** Development-only: leave the role preview. */
  exitRolePreview(): void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
