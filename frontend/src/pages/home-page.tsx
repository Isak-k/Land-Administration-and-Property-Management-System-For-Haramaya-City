import { CheckCircle2, ServerCog } from "lucide-react";
import { ApiError, apiClient } from "@/lib/api";
import { env } from "@/lib/env";
import { EmptyState } from "@/components/common/empty-state";
import { ErrorDisplay } from "@/components/common/error-display";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { PageContainer } from "@/components/layout/page-container";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useSystemHealth } from "@/features/system/use-system-health";

/**
 * Phase 1 overview page: orientation text and one real backend integration
 * (the documented health endpoint). It intentionally avoids dashboards and
 * business workflows.
 */
export function HomePage() {
  const health = useSystemHealth();

  return (
    <PageContainer
      title="Overview"
      description="Haramaya City land administration and property management portal foundation. Authorized staff use only."
    >
      <Card>
        <CardHeader>
          <CardTitle>System foundation</CardTitle>
          <CardDescription>
            This frontend establishes the shared shell, theme, routing, data
            layer, and UI primitives. Application, appointment, survey,
            parcel, certificate, and issuance workflows will be built phase by
            phase once the API contract is agreed with the backend developer.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          <p>
            The portal serves authorized staff and applicants of the Haramaya
            land administration office. Records, applicant information, and
            GIS data shown in this system are confidential and must not be
            exposed publicly.
          </p>
        </CardContent>
      </Card>

      <section aria-labelledby="backend-status-heading" className="flex flex-col gap-3">
        <h2 id="backend-status-heading" className="text-lg font-semibold tracking-tight">
          Backend connectivity
        </h2>

        {!apiClient.isConfigured ? (
          <EmptyState
            icon={ServerCog}
            title="Backend not configured"
            description={`Set VITE_API_BASE_URL in frontend/.env (see frontend/.env.example) to check backend availability. Current value: "${env.VITE_API_BASE_URL}".`}
          />
        ) : health.isPending ? (
          <LoadingIndicator label="Checking backend availability…" />
        ) : health.isError ? (
          <ErrorDisplay
            title="Backend unavailable"
            message={health.error instanceof ApiError ? health.error.message : "Health check failed."}
            onRetry={() => void health.refetch()}
          />
        ) : (
          <Card>
            <CardContent className="flex items-center gap-3 pt-6">
              <CheckCircle2 className="size-5 text-success" aria-hidden="true" />
              <p className="text-sm font-medium">
                Backend health endpoint responded; the API base URL is reachable.
              </p>
            </CardContent>
          </Card>
        )}
      </section>
    </PageContainer>
  );
}
