import { createContext } from "react";
import type { RoleCode, SessionRole } from "@/types/roles";

/**
 * Placeholder session context for Phase 2A.
 *
 * This is NOT authentication. The value carries an in-memory preview role
 * only, so routing, navigation, and dashboard structure can be built and
 * reviewed before the agreed API contract lands. Real session handling is
 * implemented in the follow-up phase strictly against
 * docs/API/API_CONTRACT.md.
 */

export interface AuthContextValue {
  /** True when a (placeholder) session role is present, even an unknown one. */
  readonly authenticated: boolean;
  readonly role: SessionRole | null;
  /** Development/test-only: adopt a provisional role for previewing layouts. */
  enterRolePreview(role: RoleCode): void;
  /** Development/test-only: leave the role preview. */
  exitRolePreview(): void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
