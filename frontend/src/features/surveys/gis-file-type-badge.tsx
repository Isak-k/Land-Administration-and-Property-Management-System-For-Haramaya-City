import { GIS_FILE_TYPE_LABELS, type GISFileType } from "@/types/surveys-api";
import { cn } from "@/lib/utils";

interface GisFileTypeBadgeProps {
  fileType: GISFileType;
  className?: string;
}

/**
 * Accessible inline badge naming an uploaded GIS file type. GIS files are
 * produced in external desktop software (e.g. QGIS) by the surveyor and
 * uploaded as exports — this app never performs GIS processing.
 */
export function GisFileTypeBadge({ fileType, className }: GisFileTypeBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border border-border bg-muted px-2.5 py-0.5 text-xs font-medium text-muted-foreground",
        className,
      )}
      aria-label={`GIS file type: ${GIS_FILE_TYPE_LABELS[fileType]}`}
    >
      {GIS_FILE_TYPE_LABELS[fileType]}
    </span>
  );
}
