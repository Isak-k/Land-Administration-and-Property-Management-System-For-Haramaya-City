import { useState } from "react";
import { ClipboardList, UserPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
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
import { SurveyTaskTable } from "@/features/surveys/survey-task-table";
import { useSurveyTasks, useSurveyors } from "@/features/surveys/use-surveys";

/**
 * Manager survey task page: assign surveyors, track progress, and open a
 * task to review submitted results.
 *
 * All mutations are frontend-only until the agreed endpoints exist; a
 * persistent notice makes this explicit.
 */
export function ManagerSurveysPage() {
  const tasks = useSurveyTasks();
  const surveyors = useSurveyors();

  const [assignTaskId, setAssignTaskId] = useState("");
  const [assignSurveyorId, setAssignSurveyorId] = useState("");
  const [scheduledDate, setScheduledDate] = useState("");
  const [instructions, setInstructions] = useState("");
  const [assignError, setAssignError] = useState("");
  const [assignNotice, setAssignNotice] = useState(false);

  const results = tasks.data?.results ?? [];
  const total = tasks.data?.count ?? 0;
  const approved = results.filter((t) => t.status === "APPROVED").length;
  const awaitingReview = results.filter((t) => t.status === "SUBMITTED").length;
  const open = results.filter(
    (t) => t.status === "ASSIGNED" || t.status === "IN_PROGRESS",
  ).length;

  function handleAssign() {
    if (!assignTaskId || !assignSurveyorId) {
      setAssignError("Select a survey task and a surveyor.");
      return;
    }
    setAssignError("");
    setAssignNotice(true);
    setAssignTaskId("");
    setAssignSurveyorId("");
    setScheduledDate("");
    setInstructions("");
  }

  return (
    <PageContainer
      title="Survey tasks"
      description="Assign field surveys to cadastral surveyors, track progress, and review submitted results."
    >
      <MockDataNotice />

      {tasks.isPending && <LoadingIndicator label="Loading survey tasks…" />}
      {tasks.isError && (
        <ErrorDisplay
          title="Could not load survey tasks"
          onRetry={() => void tasks.refetch()}
        />
      )}

      {tasks.data && (
        <Card>
          <CardHeader>
            <CardTitle>Survey overview</CardTitle>
            <CardDescription>
              {total} survey task{total === 1 ? "" : "s"} — {open} open,{" "}
              {awaitingReview} awaiting review, {approved} approved.
            </CardDescription>
          </CardHeader>
        </Card>
      )}

      {/* Assign a surveyor */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <UserPlus className="size-4" aria-hidden="true" />
            Assign a surveyor
          </CardTitle>
          <CardDescription>
            Assign a survey task to a cadastral surveyor and set a scheduled
            date. Assignment is frontend-only until the agreed endpoint exists.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {assignNotice && (
            <p
              className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
              role="status"
              data-testid="survey-assign-dev-notice"
            >
              <strong>Development notice:</strong> this assignment is reflected
              in this session only and is not saved to the backend.
            </p>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <label htmlFor="assign-task" className="text-xs font-medium">
                Survey task
              </label>
              <select
                id="assign-task"
                className="flex h-9 w-full rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
                value={assignTaskId}
                onChange={(e) => setAssignTaskId(e.target.value)}
                aria-invalid={!!assignError}
              >
                <option value="">Select a task…</option>
                {results.map((task) => (
                  <option key={task.id} value={String(task.id)}>
                    Survey task #{task.id} — {task.application_reference}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="assign-surveyor" className="text-xs font-medium">
                Cadastral surveyor
              </label>
              <select
                id="assign-surveyor"
                className="flex h-9 w-full rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
                value={assignSurveyorId}
                onChange={(e) => setAssignSurveyorId(e.target.value)}
                aria-invalid={!!assignError}
              >
                <option value="">Select a surveyor…</option>
                {(surveyors.data ?? []).map((s) => (
                  <option key={s.id} value={String(s.id)}>
                    {s.full_name}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="assign-date" className="text-xs font-medium">
                Scheduled date
              </label>
              <input
                id="assign-date"
                type="date"
                className="flex h-9 w-full rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
                value={scheduledDate}
                onChange={(e) => setScheduledDate(e.target.value)}
              />
            </div>

            <div className="flex flex-col gap-1.5 sm:col-span-2">
              <label htmlFor="assign-instructions" className="text-xs font-medium">
                Instructions
              </label>
              <textarea
                id="assign-instructions"
                rows={3}
                className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
                placeholder="Describe the field work the surveyor should carry out"
              />
            </div>
          </div>

          {assignError && (
            <p role="alert" className="text-xs text-destructive">
              {assignError}
            </p>
          )}

          <Button
            type="button"
            className="self-start"
            onClick={handleAssign}
            data-testid="survey-assign-submit"
          >
            <UserPlus className="size-4" aria-hidden="true" />
            Assign surveyor
          </Button>
        </CardContent>
      </Card>

      {tasks.data && results.length === 0 && (
        <EmptyState
          icon={ClipboardList}
          title="No survey tasks"
          description="Survey tasks created for applications will appear here."
        />
      )}

      {tasks.data && results.length > 0 && (
        <SurveyTaskTable tasks={results} caption="All survey tasks" />
      )}
    </PageContainer>
  );
}
