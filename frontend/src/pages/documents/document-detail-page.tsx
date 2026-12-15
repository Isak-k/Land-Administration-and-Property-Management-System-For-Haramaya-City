import { Link, useParams } from "react-router";
import { ArrowLeft, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { DocumentStatusBadge } from "@/features/documents/document-status-badge";
import { useDocumentDetail } from "@/features/documents/use-documents";

function formatBytes(bytes: number | null): string {
  if (bytes == null) return "—";
  return `${(bytes / 1024).toFixed(0)} KB`;
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-2 text-sm">
      <dt className="w-44 shrink-0 text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value || "—"}</dd>
    </div>
  );
}

/**
 * Document details page, shared by all authorized internal and applicant
 * roles that can reach /documents. Preview and download are intentionally
 * unavailable: no authorized backend endpoint exists yet, and private
 * storage paths or public URLs must never be exposed.
 */
export function DocumentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isPending, isError, error, refetch } = useDocumentDetail(id);

  return (
    <PageContainer
      title="Document details"
      description="Stored supporting document and its verification information."
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to="/documents">
            <ArrowLeft className="size-4" aria-hidden="true" />
            Back to documents
          </Link>
        </Button>
      }
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading document…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load document"
          message={error instanceof Error ? error.message : "An error occurred."}
          onRetry={() => void refetch()}
        />
      )}

      {data && (
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <CardTitle className="flex items-center gap-2">
                <FileText className="size-4" aria-hidden="true" />
                {data.title}
              </CardTitle>
              <DocumentStatusBadge status={data.verification_status} />
            </div>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <dl className="flex flex-col gap-1.5">
              <DetailRow
                label="Application"
                value={data.application_reference}
              />
              <DetailRow label="Requirement" value={data.requirement_name ?? "—"} />
              <DetailRow
                label="Original filename"
                value={data.original_filename}
              />
              <DetailRow label="File type" value={data.content_type} />
              <DetailRow label="File size" value={formatBytes(data.size_bytes)} />
              <DetailRow
                label="Original seen at office"
                value={data.original_seen ? "Yes" : "No"}
              />
              <DetailRow
                label="Verified by"
                value={data.verified_by_name ?? "—"}
              />
              <DetailRow
                label="Verified at"
                value={data.verified_at ? data.verified_at.slice(0, 10) : "—"}
              />
              <DetailRow label="Remarks" value={data.remarks} />
            </dl>

            <p
              className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
              data-testid="document-preview-unavailable"
            >
              <strong>Preview and download unavailable:</strong> supporting
              documents are stored privately. Viewing the file requires an
              authorized backend endpoint, which is not part of the agreed API
              contract yet.
            </p>
          </CardContent>
        </Card>
      )}
    </PageContainer>
  );
}
