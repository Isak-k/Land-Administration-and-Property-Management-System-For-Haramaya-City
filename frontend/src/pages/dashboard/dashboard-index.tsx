import { Navigate } from "react-router";
import { useAuth } from "@/auth/use-auth";
import { AccessDeniedPage } from "@/pages/access-denied-page";
import {
  DASHBOARD_ROUTES,
  isRoleCode,
} from "@/types/roles";

/**
 * Role-aware dashboard selector. Authenticated users with a recognized role
 * are routed to their own dashboard; unrecognized roles receive clear
 * access-denied feedback.
 */
export function DashboardIndexPage() {
  const { authenticated, role } = useAuth();

  if (!authenticated) {
    return <Navigate to="/login" replace />;
  }

  if (role === null || !isRoleCode(role)) {
    return <AccessDeniedPage />;
  }

  return <Navigate to={DASHBOARD_ROUTES[role]} replace />;
}
