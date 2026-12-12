import { cn } from "@/lib/utils";

interface LoadingIndicatorProps {
  /** Announced to assistive technology; defaults to a generic label. */
  label?: string;
  className?: string;
}

/** Accessible busy state for regions and full pages. */
export function LoadingIndicator({
  label = "Loading…",
  className,
}: LoadingIndicatorProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("flex items-center gap-3 text-sm text-muted-foreground", className)}
    >
      <span
        aria-hidden="true"
        className="size-5 animate-spin rounded-full border-2 border-muted border-t-primary"
      />
      <span>{label}</span>
    </div>
  );
}
