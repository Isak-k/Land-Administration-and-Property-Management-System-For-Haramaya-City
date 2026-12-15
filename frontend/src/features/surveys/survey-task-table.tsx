import { Link } from "react-router";
import { ClipboardList } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { SurveyStatusBadge } from "@/features/surveys/survey-status-badge";
import type { SurveyTaskItem } from "@/types/surveys-api";

interface SurveyTaskTableProps {
  tasks: SurveyTaskItem[];
  /** Show the assigned surveyor column. Defaults to true. */
  showSurveyor?: boolean;
  /** Optional accessible caption for the table. */
  caption?: string;
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  return value.slice(0, 10);
}

/**
 * Read-only table of survey tasks. Rows link to the task details page.
 */
export function SurveyTaskTable({
  tasks,
  showSurveyor = true,
  caption,
}: SurveyTaskTableProps) {
  return (
    <Card>
      <CardContent className="pt-4">
        <div className="overflow-x-auto">
          <table className="w-full text-sm" aria-label={caption ?? "Survey tasks"}>
            <thead>
              <tr className="border-b border-border text-left">
                <th className="pb-2 pr-4 font-semibold text-muted-foreground">
                  Task
                </th>
                {showSurveyor && (
                  <th className="hidden pb-2 pr-4 font-semibold text-muted-foreground sm:table-cell">
                    Surveyor
                  </th>
                )}
                <th className="hidden pb-2 pr-4 font-semibold text-muted-foreground md:table-cell">
                  Scheduled
                </th>
                <th className="pb-2 font-semibold text-muted-foreground">Status</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => (
                <tr
                  key={task.id}
                  className="border-b border-border last:border-0"
                  data-testid={`survey-row-${task.id}`}
                >
                  <td className="py-2 pr-4">
                    <Link
                      to={`/surveys/${task.id}`}
                      className="flex items-center gap-2 font-medium text-primary hover:underline"
                    >
                      <ClipboardList className="size-4 shrink-0" aria-hidden="true" />
                      <span className="truncate">
                        Survey task #{task.id}
                      </span>
                    </Link>
                    <span className="font-mono text-xs text-muted-foreground">
                      {task.application_reference}
                    </span>
                  </td>
                  {showSurveyor && (
                    <td className="hidden py-2 pr-4 text-xs sm:table-cell">
                      {task.assigned_surveyor_name ?? "Unassigned"}
                    </td>
                  )}
                  <td className="hidden py-2 pr-4 text-xs text-muted-foreground md:table-cell">
                    {formatDate(task.scheduled_date)}
                  </td>
                  <td className="py-2">
                    <SurveyStatusBadge status={task.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}
