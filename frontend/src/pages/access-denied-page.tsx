import { Link } from "react-router";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "@/auth/use-auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { roleLabel, ROLE_LABELS, type RoleCode } from "@/types/roles";

interface AccessDeniedPageProps {
  /** Roles that may view the guarded route, when known. */
  allowedRoles?: readonly RoleCode[];
}

/**
 * Shown when an authenticated session reaches a route its role does not
 * cover, or when the session carries an unrecognized role. Frontend guards
 * only shape the experience; the backend stays the authorization boundary.
 */
export function AccessDeniedPage({ allowedRoles }: AccessDeniedPageProps) {
  const { role } = useAuth();

  const allowedLabel =
    allowedRoles && allowedRoles.length > 0
      ? allowedRoles.map((code) => ROLE_LABELS[code]).join(", ")
      : null;

  return (
    <PageContainer
      title="Access denied"
      description="Your account does not have permission to view this page."
    >
      <Card>
        <CardContent className="flex flex-col items-start gap-4 pt-6">
          <span className="flex size-11 items-center justify-center rounded-full bg-muted">
            <ShieldAlert className="size-5 text-muted-foreground" aria-hidden="true" />
          </span>
          <p className="text-4xl font-semibold tracking-tight text-primary">403</p>
          <p className="text-sm text-muted-foreground">
            Signed-in role: {roleLabel(role)}
            {allowedLabel ? ` — this section is available to: ${allowedLabel}.` : "."}
          </p>
          <p className="max-w-2xl text-sm text-muted-foreground">
            This screen is a frontend courtesy only. Access to confidential land
            records, applicant information, and GIS data is enforced by the
            backend, which remains the source of truth for permissions.
          </p>
          <Button asChild>
            <Link to="/dashboard">Return to your dashboard</Link>
          </Button>
        </CardContent>
      </Card>
    </PageContainer>
  );
}
