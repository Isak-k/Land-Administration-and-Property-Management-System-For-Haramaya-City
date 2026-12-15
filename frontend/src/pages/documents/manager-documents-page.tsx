import { FileText } from "lucide-react";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { EmptyState } from "@/components/common/empty-state";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { DocumentTable } from "@/features/documents/document-table";
import { useAllDocuments } from "@/features/documents/use-documents";

/**
 * Manager document oversight page.
 *
 * Read-only overview of every stored document and its verification status.
 * Files are listed by name only; no storage path or download URL is exposed.
 */
export function ManagerDocumentsPage() {
  const { data, isPending, isError, refetch } = useAllDocuments();

  const total = data?.count ?? 0;
  const verified =
    data?.results.filter((d) => d.verification_status === "VERIFIED").length ?? 0;
  const pending =
    data?.results.filter((d) => d.verification_status === "PENDING").length ?? 0;
  const rejected =
    data?.results.filter((d) => d.verification_status === "REJECTED").length ?? 0;

  return (
    <PageContainer
      title="Documents"
      description="Oversight of supporting documents across applications and their verification status."
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading documents…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load documents"
          onRetry={() => void refetch()}
        />
      )}

      {data && (
        <Card>
          <CardHeader>
            <CardTitle>Document overview</CardTitle>
            <CardDescription>
              {total} document{total === 1 ? "" : "s"} on record — {verified}{" "}
              verified, {pending} pending, {rejected} rejected.
            </CardDescription>
          </CardHeader>
        </Card>
      )}

      {data && data.results.length === 0 && (
        <EmptyState
          icon={FileText}
          title="No documents on record"
          description="Documents uploaded through the agreed API endpoint will appear here."
        />
      )}

      {data && data.results.length > 0 && (
        <DocumentTable documents={data.results} caption="All documents" />
      )}
    </PageContainer>
  );
}
