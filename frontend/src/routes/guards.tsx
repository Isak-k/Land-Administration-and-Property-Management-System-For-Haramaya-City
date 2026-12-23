import { Navigate, Outlet } from "react-router";
import type { ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/auth/use-auth";
import { AccessDeniedPage } from "@/pages/access-denied-page";
import { isRoleCode, type RoleCode } from "@/types/roles";

/**
 * Route guards.
 *
 * These guards keep unauthenticated users on the sign-in screen and give
 * authenticated users clear access-denied feedback when a route belongs to
 * another role. They are UX structure only — hiding navigation is never
 * treated as authorization, and the backend enforces every permission.
 */

/**
 * Shown while the initial GET /api/auth/me/ request is in flight, so protected
 * routes do not redirect to /login before the session is resolved.
 */
function AuthLoading() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex min-h-[40vh] flex-col items-center justify-center gap-3 text-sm text-muted-foreground"
    >
      <Loader2 className="size-5 animate-spin" aria-hidden="true" />
      Checking your session…
    </div>
  );
}

/** Wraps protected route children; redirects unauthenticated visits to /login. */
export function RequireAuth() {
  const { status, authenticated } = useAuth();

  if (status === "loading") {
    return <AuthLoading />;
  }

  if (!authenticated) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}

interface RequireRolesProps {
  /** Role codes allowed on the guarded route. */
  roles: readonly RoleCode[];
  children: ReactNode;
}

/** Renders children only for the listed roles; otherwise denies access. */
export function RequireRoles({ roles, children }: RequireRolesProps) {
  const { status, authenticated, role } = useAuth();

  if (status === "loading") {
    return <AuthLoading />;
  }

  if (!authenticated) {
    return <Navigate to="/login" replace />;
  }

  // UNKNOWN and null roles never satisfy a role requirement.
  const allowed = role !== null && isRoleCode(role) && roles.includes(role);

  return allowed ? children : <AccessDeniedPage allowedRoles={roles} />;
}
