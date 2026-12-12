import {
  APPLICATION_STATUS_LABELS,
  TERMINAL_STATUSES,
  type ApplicationStatus,
} from "@/types/application-api";
import { cn } from "@/lib/utils";

interface ApplicationStatusBadgeProps {
  status: ApplicationStatus;
  className?: string;
}

function statusClass(status: ApplicationStatus): string {
  if (status === "ACCEPTED" || status === "COMPLETED" || status === "CERTIFICATE_RECEIVED") {
    return "bg-success/10 text-success border border-success/20";
  }
  if (status === "REJECTED" || status === "WITHDRAWN") {
    return "bg-destructive/10 text-destructive border border-destructive/20";
  }
  if (status === "RETURNED_FOR_CORRECTION") {
    return "bg-warning/10 text-warning border border-warning/20";
  }
  if (status === "SUBMITTED" || status === "UNDER_REVIEW") {
    return "bg-primary/10 text-primary border border-primary/20";
  }
  return "bg-muted text-muted-foreground border border-border";
}

/** Accessible inline badge for an application's lifecycle status. */
export function ApplicationStatusBadge({
  status,
  className,
}: ApplicationStatusBadgeProps) {
  const isTerminal = TERMINAL_STATUSES.includes(status);

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        statusClass(status),
        className,
      )}
      aria-label={`Status: ${APPLICATION_STATUS_LABELS[status]}${isTerminal ? " (final)" : ""}`}
    >
      {APPLICATION_STATUS_LABELS[status]}
    </span>
  );
}
