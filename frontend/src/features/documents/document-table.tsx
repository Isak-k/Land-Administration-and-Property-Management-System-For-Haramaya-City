import { Link } from "react-router";
import { FileText } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { DocumentStatusBadge } from "@/features/documents/document-status-badge";
import type { DocumentListItem } from "@/types/documents-api";

interface DocumentTableProps {
  documents: DocumentListItem[];
  /** Show the owning application reference column. Defaults to true. */
  showApplication?: boolean;
  /** Optional accessible caption for the table. */
  caption?: string;
}

/**
 * Read-only table of stored documents. Files are listed by name only — no
 * storage path or download URL is ever rendered, because no authorized
 * backend endpoint exists yet.
 */
export function DocumentTable({
  documents,
  showApplication = true,
  caption,
}: DocumentTableProps) {
  return (
    <Card>
      <CardContent className="pt-4">
        <div className="overflow-x-auto">
          <table className="w-full text-sm" aria-label={caption ?? "Documents"}>
            <thead>
              <tr className="border-b border-border text-left">
                <th className="pb-2 pr-4 font-semibold text-muted-foreground">
                  Document
                </th>
                {showApplication && (
                  <th className="pb-2 pr-4 font-semibold text-muted-foreground">
                    Application
                  </th>
                )}
                <th className="hidden pb-2 pr-4 font-semibold text-muted-foreground sm:table-cell">
                  Requirement
                </th>
                <th className="pb-2 font-semibold text-muted-foreground">Status</th>
              </tr>
            </thead>
            <tbody>
              {documents.map((doc) => (
                <tr
                  key={doc.id}
                  className="border-b border-border last:border-0"
                  data-testid={`document-row-${doc.id}`}
                >
                  <td className="py-2 pr-4">
                    <Link
                      to={`/documents/${doc.id}`}
                      className="flex items-center gap-2 font-medium text-primary hover:underline"
                    >
                      <FileText className="size-4 shrink-0" aria-hidden="true" />
                      <span className="truncate">{doc.title}</span>
                    </Link>
                    <span className="text-xs text-muted-foreground">
                      {doc.original_filename}
                    </span>
                  </td>
                  {showApplication && (
                    <td className="py-2 pr-4 font-mono text-xs">
                      {doc.application_reference}
                    </td>
                  )}
                  <td className="hidden py-2 pr-4 text-xs text-muted-foreground sm:table-cell">
                    {doc.requirement_name ?? "—"}
                  </td>
                  <td className="py-2">
                    <DocumentStatusBadge status={doc.verification_status} />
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
