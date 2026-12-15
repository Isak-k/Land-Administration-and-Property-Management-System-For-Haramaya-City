import {
  OFFICE_APPOINTMENT_STATUS_LABELS,
  type OfficeAppointmentStatus,
} from "@/types/appointments-api";
import { cn } from "@/lib/utils";

interface AppointmentStatusBadgeProps {
  status: OfficeAppointmentStatus;
  className?: string;
}

function statusClass(status: OfficeAppointmentStatus): string {
  if (status === "BOOKED") return "bg-primary/10 text-primary border border-primary/20";
  if (status === "COMPLETED") return "bg-success/10 text-success border border-success/20";
  if (status === "CANCELLED" || status === "NO_SHOW")
    return "bg-destructive/10 text-destructive border border-destructive/20";
  return "bg-muted text-muted-foreground border border-border";
}

/** Accessible inline badge for an office appointment status. */
export function AppointmentStatusBadge({
  status,
  className,
}: AppointmentStatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        statusClass(status),
        className,
      )}
      aria-label={`Status: ${OFFICE_APPOINTMENT_STATUS_LABELS[status]}`}
    >
      {OFFICE_APPOINTMENT_STATUS_LABELS[status]}
    </span>
  );
}
