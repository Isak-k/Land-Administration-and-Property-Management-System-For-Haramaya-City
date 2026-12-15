import {
  SURVEY_TASK_STATUS_LABELS,
  type SurveyTaskStatus,
} from "@/types/surveys-api";
import { cn } from "@/lib/utils";

interface SurveyStatusBadgeProps {
  status: SurveyTaskStatus;
  className?: string;
}

function statusClass(status: SurveyTaskStatus): string {
  if (status === "APPROVED")
    return "bg-success/10 text-success border border-success/20";
  if (status === "RETURNED_FOR_CORRECTION")
    return "bg-destructive/10 text-destructive border border-destructive/20";
  if (status === "CANCELLED")
    return "bg-muted text-muted-foreground border border-border";
  if (status === "IN_PROGRESS" || status === "SUBMITTED")
    return "bg-primary/10 text-primary border border-primary/20";
  return "bg-warning/10 text-warning border border-warning/20";
}

/** Accessible inline badge for a survey task status. */
export function SurveyStatusBadge({ status, className }: SurveyStatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        statusClass(status),
        className,
      )}
      aria-label={`Survey status: ${SURVEY_TASK_STATUS_LABELS[status]}`}
    >
      {SURVEY_TASK_STATUS_LABELS[status]}
    </span>
  );
}
