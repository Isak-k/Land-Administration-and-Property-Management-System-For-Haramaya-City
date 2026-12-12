import { useCallback, useMemo, useState, type PropsWithChildren } from "react";
import { isRoleCode, type RoleCode, type SessionRole } from "@/types/roles";
import { AuthContext, type AuthContextValue } from "@/auth/auth-context";

interface AuthProviderProps extends PropsWithChildren {
  /**
   * Initial preview role for tests and development inspection. Production
   * always boots unauthenticated; real sessions arrive with the contract.
   */
  previewRole?: SessionRole | null;
}

/**
 * Provides the placeholder session state described in `auth-context.ts`.
 * Holds at most an in-memory preview role: no credentials, tokens, cookies,
 * persistence, or backend calls.
 */
export function AuthProvider({ children, previewRole = null }: AuthProviderProps) {

  const [role, setRole] = useState<SessionRole | null>(previewRole);

  const enterRolePreview = useCallback((next: RoleCode) => {
    setRole(isRoleCode(next) ? next : "UNKNOWN");
  }, []);

  const exitRolePreview = useCallback(() => {
    setRole(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      authenticated: role !== null,
      role,
      enterRolePreview,
      exitRolePreview,
    }),
    [role, enterRolePreview, exitRolePreview],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
