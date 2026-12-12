import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { ApplicationStatusBadge } from "@/features/applications/application-status-badge";
import { EmptyState } from "@/components/common/empty-state";
import { FileText } from "lucide-react";
import type { ApplicationListItem } from "@/types/application-api";

interface ApplicationListTableProps {
  items: ApplicationListItem[];
  /** Base route for detail links, e.g. "/applications" or "/applications/review". */
  detailBasePath?: string;
  /** Label used on the action button for each row. */
  actionLabel?: string;
  /** Additional heading description shown at the top. */
  description?: string;
  emptyTitle?: string;
  emptyDescription?: string;
}

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(iso));
}

/**
 * Reusable table of application list items. Used by the applicant list,
 * officer queue, and manager queue pages.
 */
export function ApplicationListTable({
  items,
  detailBasePath = "/applications",
  actionLabel = "View",
  description,
  emptyTitle = "No applications",
  emptyDescription = "There are no applications to display here.",
}: ApplicationListTableProps) {
  if (items.length === 0) {
    return (
      <EmptyState
        icon={FileText}
        title={emptyTitle}
        description={emptyDescription}
      />
    );
  }

  return (
    <Card>
      {description && (
        <CardHeader>
          <CardTitle className="sr-only">Application list</CardTitle>
          <CardDescription>{description}</CardDescription>
        </CardHeader>
      )}
      <CardContent className={description ? undefined : "pt-6"}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm" role="table" aria-label="Applications">
            <thead>
              <tr className="border-b border-border text-left">
                <th className="pb-3 pr-4 font-semibold text-muted-foreground">Reference</th>
                <th className="pb-3 pr-4 font-semibold text-muted-foreground">Service</th>
                <th className="pb-3 pr-4 hidden font-semibold text-muted-foreground sm:table-cell">Applicant</th>
                <th className="pb-3 pr-4 font-semibold text-muted-foreground">Status</th>
                <th className="pb-3 pr-4 hidden font-semibold text-muted-foreground md:table-cell">Submitted</th>
                <th className="pb-3 font-semibold text-muted-foreground">
                  <span className="sr-only">Action</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr
                  key={item.id}
                  className="border-b border-border last:border-0 hover:bg-muted/30"
                >
                  <td className="py-3 pr-4 font-mono text-xs text-muted-foreground">
                    {item.reference_number}
                  </td>
                  <td className="py-3 pr-4">{item.application_type_name}</td>
                  <td className="py-3 pr-4 hidden sm:table-cell">
                    {item.primary_applicant_name ?? "—"}
                  </td>
                  <td className="py-3 pr-4">
                    <ApplicationStatusBadge status={item.status} />
                  </td>
                  <td className="py-3 pr-4 hidden text-muted-foreground md:table-cell">
                    {formatDate(item.submitted_at)}
                  </td>
                  <td className="py-3">
                    <Button
                      asChild
                      variant="outline"
                      size="sm"
                    >
                      <Link to={`${detailBasePath}/${item.id}`}>
                        {actionLabel}
                      </Link>
                    </Button>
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
