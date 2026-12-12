import { Link, Navigate, useNavigate } from "react-router";
import { Landmark, Lock } from "lucide-react";
import { useAuth } from "@/auth/use-auth";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { ROLE_CODES, ROLE_LABELS, type RoleCode } from "@/types/roles";
import { env } from "@/lib/env";

/**
 * Sign-in placeholder for Phase 2A.
 *
 * Authentication is deliberately NOT implemented here: no credentials are
 * collected and nothing is validated against a backend. The real login form,
 * error handling, and session behavior are built in the follow-up phase
 * strictly against the agreed API contract (docs/API/API_CONTRACT.md).
 *
 * The role chooser below is a clearly labeled development preview for
 * inspecting dashboards and navigation; it is hidden in production builds
 * and is not an authentication mechanism.
 */
export function LoginPage() {
  const { authenticated, enterRolePreview } = useAuth();
  const navigate = useNavigate();

  if (authenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  const showPreview = import.meta.env.DEV;

  return (
    <PageContainer
      title="Sign in"
      description="Authorized staff and applicants sign in to the Haramaya land administration portal."
    >
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Landmark className="size-5 text-primary" aria-hidden="true" />
            {env.VITE_APP_NAME}
          </CardTitle>
          <CardDescription>
            Authentication is not enabled yet. Sign-in with real accounts
            arrives together with the agreed API contract; until then no
            credentials are requested or stored.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 text-sm text-muted-foreground">
          <p className="flex items-center gap-2">
            <Lock className="size-4 shrink-0" aria-hidden="true" />
            Records, applicant information, and GIS data in this system are
            confidential and restricted to authorized accounts.
          </p>
          <Button asChild variant="outline" className="self-start">
            <Link to="/">Back to the portal overview</Link>
          </Button>
        </CardContent>
      </Card>

      {showPreview ? (
        <Card data-testid="role-preview">
          <CardHeader>
            <CardTitle>Development preview — not authentication</CardTitle>
            <CardDescription>
              Choose a provisional role to inspect that role&apos;s navigation
              and dashboard layout. This control is development-only, involves
              no credentials, and loads no data.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {ROLE_CODES.map((code: RoleCode) => (
              <Button
                key={code}
                variant="secondary"
                onClick={() => {
                  enterRolePreview(code);
                  navigate("/dashboard");
                }}
              >
                {ROLE_LABELS[code]}
              </Button>
            ))}
          </CardContent>
        </Card>
      ) : null}
    </PageContainer>
  );
}
