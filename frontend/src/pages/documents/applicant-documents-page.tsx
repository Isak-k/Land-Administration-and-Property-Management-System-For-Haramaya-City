import { useState } from "react";
import { FileText, ListChecks } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { EmptyState } from "@/components/common/empty-state";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { DocumentUploadPanel } from "@/features/documents/document-upload-panel";
import { DocumentTable } from "@/features/documents/document-table";
import {
  useDocumentRequirements,
  useMyDocuments,
} from "@/features/documents/use-documents";
import type { AttachedDocument } from "@/types/application";

/**
 * Applicant document management page.
 *
 * Shows configured document requirements, the applicant's uploaded
 * documents and their verification status, and an upload panel for staging
 * new documents. Staging is browser-memory only until the agreed upload
 * endpoint exists.
 */
export function ApplicantDocumentsPage() {
  const requirements = useDocumentRequirements();
  const myDocs = useMyDocuments();
  const [staged, setStaged] = useState<AttachedDocument[]>([]);

  function handleAdd(doc: AttachedDocument) {
    setStaged((prev) => [...prev, doc]);
  }

  function handleRemove(localId: string) {
    setStaged((prev) => prev.filter((doc) => doc.localId !== localId));
  }

  return (
    <PageContainer
      title="My documents"
      description="Supporting documents for your applications and their verification status."
    >
      <MockDataNotice />

      {/* Required documents */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ListChecks className="size-4" aria-hidden="true" />
            Required documents
          </CardTitle>
          <CardDescription>
            Documents the office expects with an application. Requirements are
            configured by the administrator.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {requirements.isPending && (
            <LoadingIndicator label="Loading requirements…" />
          )}
          {requirements.isError && (
            <ErrorDisplay
              title="Could not load document requirements"
              onRetry={() => void requirements.refetch()}
            />
          )}
          {requirements.data && requirements.data.length > 0 && (
            <ul className="flex flex-col gap-2" role="list">
              {requirements.data.map((req) => (
                <li
                  key={req.id}
                  className="flex flex-col gap-0.5 rounded-md border border-border p-3"
                >
                  <div className="flex items-center gap-2">
                    <FileText
                      className="size-4 shrink-0 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <span className="text-sm font-medium">{req.name}</span>
                    <span className="text-xs text-muted-foreground">
                      {req.is_mandatory ? "Mandatory" : "Optional"}
                    </span>
                  </div>
                  {req.description && (
                    <p className="text-xs text-muted-foreground">
                      {req.description}
                    </p>
                  )}
                  {req.requires_original_verification && (
                    <p className="text-xs text-muted-foreground">
                      Original must be presented at the office.
                    </p>
                  )}
                  {req.application_type_name && (
                    <p className="text-xs text-muted-foreground">
                      Applies to: {req.application_type_name}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {/* Uploaded documents */}
      <section aria-labelledby="my-documents-heading">
        <h2
          id="my-documents-heading"
          className="mb-3 text-base font-semibold"
        >
          Uploaded documents
        </h2>
        {myDocs.isPending && <LoadingIndicator label="Loading documents…" />}
        {myDocs.isError && (
          <ErrorDisplay
            title="Could not load documents"
            onRetry={() => void myDocs.refetch()}
          />
        )}
        {myDocs.data && myDocs.data.results.length === 0 && (
          <EmptyState
            icon={FileText}
            title="No documents uploaded"
            description="Attach supporting documents below. They will appear here once uploaded through the agreed API endpoint."
          />
        )}
        {myDocs.data && myDocs.data.results.length > 0 && (
          <DocumentTable
            documents={myDocs.data.results}
            caption="My uploaded documents"
          />
        )}
      </section>

      {/* Upload */}
      <section aria-labelledby="upload-documents-heading">
        <h2 id="upload-documents-heading" className="mb-3 text-base font-semibold">
          Add a document
        </h2>
        <DocumentUploadPanel
          confirmedDocuments={myDocs.data?.results}
          stagedDocuments={staged}
          onAdd={handleAdd}
          onRemove={handleRemove}
        />
      </section>
    </PageContainer>
  );
}
