import {
  DOCUMENT_VERIFICATION_LABELS,
  type DocumentVerificationStatus,
} from "@/types/application-api";
import { cn } from "@/lib/utils";

interface DocumentStatusBadgeProps {
  status: DocumentVerificationStatus;
  className?: string;
}

function statusClass(status: DocumentVerificationStatus): string {
  if (status === "VERIFIED")
    return "bg-success/10 text-success border border-success/20";
  if (status === "REJECTED")
    return "bg-destructive/10 text-destructive border border-destructive/20";
  return "bg-warning/10 text-warning border border-warning/20";
}

/** Accessible inline badge for a document verification status. */
export function DocumentStatusBadge({
  status,
  className,
}: DocumentStatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        statusClass(status),
        className,
      )}
      aria-label={`Verification: ${DOCUMENT_VERIFICATION_LABELS[status]}`}
    >
      {DOCUMENT_VERIFICATION_LABELS[status]}
    </span>
  );
}
