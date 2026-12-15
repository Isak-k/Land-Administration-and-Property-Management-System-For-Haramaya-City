import { Link } from "react-router";
import { ClipboardList } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { EmptyState } from "@/components/common/empty-state";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { SurveyStatusBadge } from "@/features/surveys/survey-status-badge";
import { useMySurveyTasks } from "@/features/surveys/use-surveys";

function formatDate(value: string | null): string {
  return value ? value.slice(0, 10) : "—";
}

/**
 * Cadastral Surveyor's task page.
 *
 * Lists the survey tasks assigned to the signed-in surveyor and links to a
 * task to record progress and submit results. All interactions are
 * frontend-only until the agreed endpoints exist.
 */
export function SurveyorSurveysPage() {
  const { data, isPending, isError, refetch } = useMySurveyTasks();

  const results = data?.results ?? [];
  const open = results.filter(
    (t) => t.status === "ASSIGNED" || t.status === "IN_PROGRESS",
  ).length;
  const submitted = results.filter((t) => t.status === "SUBMITTED").length;

  return (
    <PageContainer
      title="My survey tasks"
      description="Field surveys assigned to you, their progress, and result submission."
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading your survey tasks…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load your survey tasks"
          onRetry={() => void refetch()}
        />
      )}

      {data && (
        <Card>
          <CardHeader>
            <CardTitle>Progress</CardTitle>
            <CardDescription>
              {results.length} task{results.length === 1 ? "" : "s"} assigned —{" "}
              {open} awaiting field work, {submitted} submitted.
            </CardDescription>
          </CardHeader>
        </Card>
      )}

      {data && results.length === 0 && (
        <EmptyState
          icon={ClipboardList}
          title="No survey tasks assigned"
          description="Tasks assigned to you by the Manager will appear here."
        />
      )}

      {data && results.length > 0 && (
        <ul className="flex flex-col gap-3" role="list">
          {results.map((task) => (
            <li key={task.id}>
              <Card>
                <CardHeader>
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <CardTitle>Survey task #{task.id}</CardTitle>
                      <CardDescription>
                        <span className="font-mono">
                          {task.application_reference}
                        </span>
                        {" — scheduled "}
                        {formatDate(task.scheduled_date)}
                      </CardDescription>
                    </div>
                    <SurveyStatusBadge status={task.status} />
                  </div>
                </CardHeader>
                <CardContent className="flex flex-col gap-2">
                  {task.instructions && (
                    <p className="text-xs text-muted-foreground">
                      Instructions: {task.instructions}
                    </p>
                  )}
                  <Link
                    to={`/surveys/${task.id}`}
                    className="text-xs font-medium text-primary hover:underline"
                  >
                    View details
                  </Link>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </PageContainer>
  );
}
