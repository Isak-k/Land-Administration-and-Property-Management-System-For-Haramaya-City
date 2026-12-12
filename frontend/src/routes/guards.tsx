import { Navigate, Outlet } from "react-router";
import type { ReactNode } from "react";
import { useAuth } from "@/auth/use-auth";
import { AccessDeniedPage } from "@/pages/access-denied-page";
import { isRoleCode, type RoleCode } from "@/types/roles";

/**
 * Route guards for the Phase 2A structure.
 *
 * These guards keep unauthenticated users on the sign-in screen and give
 * authenticated users clear access-denied feedback when a route belongs to
 * another role. They are UX structure only — hiding navigation is never
 * treated as authorization, and the backend enforces every permission.
 */

/** Wraps protected route children; redirects unauthenticated visits to /login. */
export function RequireAuth() {
  const { authenticated } = useAuth();

  if (!authenticated) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}

interface RequireRolesProps {
  /** Provisional role codes allowed on the guarded route. */
  roles: readonly RoleCode[];
  children: ReactNode;
}

/** Renders children only for the listed roles; otherwise denies access. */
export function RequireRoles({ roles, children }: RequireRolesProps) {
  const { authenticated, role } = useAuth();

  if (!authenticated) {
    return <Navigate to="/login" replace />;
  }

  const allowed = role !== null && isRoleCode(role) && roles.includes(role);

  return allowed ? children : <AccessDeniedPage allowedRoles={roles} />;
}
