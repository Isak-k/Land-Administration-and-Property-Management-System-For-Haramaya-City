import { useState } from "react";
import { Link } from "react-router";
import { CheckCircle2, FileSearch, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { EmptyState } from "@/components/common/empty-state";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { DocumentStatusBadge } from "@/features/documents/document-status-badge";
import { useDocumentsForReview } from "@/features/documents/use-documents";
import { DOCUMENT_VERIFICATION_LABELS } from "@/types/application-api";
import type { DocumentVerificationStatus } from "@/types/application-api";
import { cn } from "@/lib/utils";

/**
 * Registration Officer document-review page.
 *
 * Lists documents awaiting verification. Verify / reject / original-seen
 * actions are local UI-only state until the agreed verification endpoint
 * exists; a persistent notice makes this explicit.
 */
export function OfficerDocumentsPage() {
  const { data, isPending, isError, refetch } = useDocumentsForReview();
  const [statusById, setStatusById] = useState<
    Record<number, DocumentVerificationStatus>
  >({});
  const [originalSeenById, setOriginalSeenById] = useState<
    Record<number, boolean>
  >({});
  const [rejectReasonById, setRejectReasonById] = useState<
    Record<number, string>
  >({});
  const [reasonErrorById, setReasonErrorById] = useState<Record<number, string>>(
    {},
  );
  const [notice, setNotice] = useState(false);

  function statusOf(id: number, fallback: DocumentVerificationStatus) {
    return statusById[id] ?? fallback;
  }

  function handleVerify(id: number) {
    setStatusById((prev) => ({ ...prev, [id]: "VERIFIED" }));
    setReasonErrorById((prev) => ({ ...prev, [id]: "" }));
    setNotice(true);
  }

  function handleReject(id: number) {
    const reason = (rejectReasonById[id] ?? "").trim();
    if (!reason) {
      setReasonErrorById((prev) => ({
        ...prev,
        [id]: "A reason is required to reject a document.",
      }));
      return;
    }
    setStatusById((prev) => ({ ...prev, [id]: "REJECTED" }));
    setReasonErrorById((prev) => ({ ...prev, [id]: "" }));
    setNotice(true);
  }

  function handleToggleOriginalSeen(id: number, current: boolean) {
    setOriginalSeenById((prev) => ({ ...prev, [id]: !current }));
    setNotice(true);
  }

  return (
    <PageContainer
      title="Document review"
      description="Documents submitted with applications, awaiting verification."
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading documents…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load documents"
          onRetry={() => void refetch()}
        />
      )}
      {data && data.results.length === 0 && (
        <EmptyState
          icon={FileSearch}
          title="No documents awaiting review"
          description="Newly submitted documents will appear here for verification."
        />
      )}

      {data && data.results.length > 0 && (
        <div
          className="flex flex-col gap-4"
          data-testid="document-review-list"
        >
          {notice && (
            <p
              className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
              role="status"
              data-testid="document-review-dev-notice"
            >
              <strong>Development notice:</strong> Document verification changes
              are reflected in this session only and are not saved to the backend.
            </p>
          )}

          {data.results.map((doc) => {
            const status = statusOf(doc.id, doc.verification_status);
            const originalSeen =
              originalSeenById[doc.id] ?? doc.original_seen;
            const isVerified = status === "VERIFIED";
            const isRejected = status === "REJECTED";

            return (
              <Card
                key={doc.id}
                data-testid={`document-review-${doc.id}`}
                className={cn(
                  isVerified && "border-success/30 bg-success/5",
                  isRejected && "border-destructive/30 bg-destructive/5",
                )}
              >
                <CardHeader>
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <CardTitle>{doc.title}</CardTitle>
                      <CardDescription>
                        <Link
                          to={`/documents/${doc.id}`}
                          className="font-mono text-primary hover:underline"
                        >
                          {doc.application_reference}
                        </Link>
                        {doc.requirement_name && ` — ${doc.requirement_name}`}
                      </CardDescription>
                    </div>
                    <DocumentStatusBadge status={status} />
                  </div>
                </CardHeader>
                <CardContent className="flex flex-col gap-3">
                  <p className="text-xs text-muted-foreground">
                    {doc.original_filename}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Preview and download are not available — they require an
                    authorized backend endpoint.
                  </p>

                  <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                    <div className="flex flex-1 flex-col gap-1.5">
                      <label
                        htmlFor={`reject-reason-${doc.id}`}
                        className="text-xs font-medium"
                      >
                        Rejection reason
                      </label>
                      <Input
                        id={`reject-reason-${doc.id}`}
                        value={rejectReasonById[doc.id] ?? ""}
                        onChange={(e) => {
                          const value = e.target.value;
                          setRejectReasonById((prev) => ({
                            ...prev,
                            [doc.id]: value,
                          }));
                        }}
                        aria-invalid={!!reasonErrorById[doc.id]}
                        placeholder="Explain why the document is rejected"
                      />
                      {reasonErrorById[doc.id] && (
                        <p role="alert" className="text-xs text-destructive">
                          {reasonErrorById[doc.id]}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant={isVerified ? "outline" : "default"}
                      aria-pressed={isVerified}
                      onClick={() => handleVerify(doc.id)}
                    >
                      <CheckCircle2 className="size-3.5" aria-hidden="true" />
                      Mark as verified
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant={isRejected ? "outline" : "destructive"}
                      aria-pressed={isRejected}
                      onClick={() => handleReject(doc.id)}
                    >
                      <XCircle className="size-3.5" aria-hidden="true" />
                      Reject
                    </Button>
                    <label className="flex items-center gap-1.5 text-xs">
                      <input
                        type="checkbox"
                        checked={originalSeen}
                        onChange={() =>
                          handleToggleOriginalSeen(doc.id, originalSeen)
                        }
                        className="accent-primary"
                        aria-label={`Original document for "${doc.title}" seen`}
                      />
                      Original seen at office
                    </label>
                  </div>

                  {doc.verified_by_name && (
                    <p className="text-xs text-muted-foreground">
                      Last verified by {doc.verified_by_name}
                      {doc.verified_at && ` on ${doc.verified_at.slice(0, 10)}`}
                      {" — current status: "}
                      {DOCUMENT_VERIFICATION_LABELS[doc.verification_status]}
                    </p>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </PageContainer>
  );
}
