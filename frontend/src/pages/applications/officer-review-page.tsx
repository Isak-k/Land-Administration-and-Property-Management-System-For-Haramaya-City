import { useState } from "react";
import { Link, useParams } from "react-router";
import { ArrowLeft, CheckCircle2, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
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
import { ApplicationStatusBadge } from "@/features/applications/application-status-badge";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { useApplicationDetail } from "@/features/applications/use-application-detail";
import {
  DOCUMENT_VERIFICATION_LABELS,
  PARTICIPANT_ROLE_LABELS,
  type DocumentVerificationStatus,
} from "@/types/application-api";
import { cn } from "@/lib/utils";

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(iso));
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-2 text-sm">
      <dt className="w-40 shrink-0 text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value || "—"}</dd>
    </div>
  );
}

/**
 * Registration Officer's document-verification view for a single application.
 *
 * Shows the full application record plus per-document verification controls.
 * The toggle actions are frontend-only placeholder interactions until the
 * agreed PATCH /api/applications/{id}/documents/{doc_id}/ endpoint exists.
 */
export function OfficerReviewPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isPending, isError, error, refetch } = useApplicationDetail(id);

  // Local UI-only verification state; not persisted to backend yet.
  const [localVerification, setLocalVerification] = useState<
    Record<number, DocumentVerificationStatus>
  >({});
  const [localOriginalSeen, setLocalOriginalSeen] = useState<
    Record<number, boolean>
  >({});
  const [verificationNotice, setVerificationNotice] = useState(false);

  function getDocStatus(docId: number, defaultStatus: DocumentVerificationStatus) {
    return localVerification[docId] ?? defaultStatus;
  }
  function getOriginalSeen(docId: number, defaultValue: boolean) {
    return localOriginalSeen[docId] ?? defaultValue;
  }

  function handleToggleVerification(docId: number, currentStatus: DocumentVerificationStatus) {
    const next: DocumentVerificationStatus =
      currentStatus === "VERIFIED" ? "PENDING" : "VERIFIED";
    setLocalVerification((prev) => ({ ...prev, [docId]: next }));
    setVerificationNotice(true);
  }

  function handleToggleOriginalSeen(docId: number, currentValue: boolean) {
    setLocalOriginalSeen((prev) => ({ ...prev, [docId]: !currentValue }));
    setVerificationNotice(true);
  }

  return (
    <PageContainer
      title="Review application"
      description="Registration Officer review — verify applicant information and supporting documents."
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to="/applications/review">
            <ArrowLeft className="size-4" aria-hidden="true" />
            Back to queue
          </Link>
        </Button>
      }
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading application…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load application"
          message={error instanceof Error ? error.message : "An error occurred."}
          onRetry={() => void refetch()}
        />
      )}

      {data && (
        <>
          {/* Reference + status */}
          <Card>
            <CardHeader>
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="font-mono text-sm text-muted-foreground">
                    {data.reference_number}
                  </p>
                  <p className="mt-1 text-lg font-semibold">
                    {data.application_type_name}
                  </p>
                </div>
                <ApplicationStatusBadge status={data.status} />
              </div>
            </CardHeader>
            <CardContent>
              <dl className="flex flex-col gap-1.5">
                <DetailRow
                  label="Channel"
                  value={data.channel === "ONLINE" ? "Online" : "Walk-in"}
                />
                <DetailRow label="Submitted" value={formatDate(data.submitted_at)} />
              </dl>
            </CardContent>
          </Card>

          {/* Participants */}
          {data.participants.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Applicant and participants</CardTitle>
                <CardDescription>
                  Verify identity against original documents.
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                {data.participants.map((p) => (
                  <div
                    key={p.id}
                    className="rounded-md border border-border p-3"
                  >
                    <div className="mb-1 flex items-center gap-2">
                      <span className="font-semibold text-sm">{p.person.full_name}</span>
                      <span className="text-xs text-muted-foreground">
                        {PARTICIPANT_ROLE_LABELS[p.participant_role]}
                        {p.is_primary && " — primary"}
                      </span>
                    </div>
                    <dl className="grid gap-1 sm:grid-cols-2 text-xs">
                      <DetailRow label="National ID" value={p.person.national_id ?? "—"} />
                      <DetailRow label="Phone" value={p.person.phone} />
                      <DetailRow label="Email" value={p.person.email} />
                      <DetailRow label="Address" value={p.person.address} />
                    </dl>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {/* Document verification */}
          {data.documents.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Document verification</CardTitle>
                <CardDescription>
                  Mark each document as verified after inspecting the original.
                  These controls are frontend-only until the agreed API endpoint
                  is available; changes are not saved to the backend.
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3" data-testid="document-verification-panel">
                {verificationNotice && (
                  <p
                    className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
                    role="status"
                    data-testid="verification-dev-notice"
                  >
                    <strong>Development notice:</strong> Verification status changes
                    are reflected in this session only and are not saved to the
                    backend.
                  </p>
                )}

                {data.documents.map((doc) => {
                  const currentStatus = getDocStatus(doc.id, doc.verification_status);
                  const currentOriginalSeen = getOriginalSeen(doc.id, doc.original_seen);
                  const isVerified = currentStatus === "VERIFIED";

                  return (
                    <div
                      key={doc.id}
                      className={cn(
                        "rounded-lg border p-3 flex flex-col gap-2",
                        isVerified ? "border-success/30 bg-success/5" : "border-border",
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-medium">{doc.title}</p>
                          {doc.requirement_name && (
                            <p className="text-xs text-muted-foreground">
                              {doc.requirement_name}
                            </p>
                          )}
                          <p className="text-xs text-muted-foreground">
                            {doc.original_filename}
                          </p>
                        </div>
                        <span className="shrink-0 text-xs font-medium text-muted-foreground">
                          {DOCUMENT_VERIFICATION_LABELS[currentStatus]}
                        </span>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant={isVerified ? "outline" : "default"}
                          onClick={() => handleToggleVerification(doc.id, currentStatus)}
                          aria-pressed={isVerified}
                        >
                          {isVerified ? (
                            <XCircle className="size-3.5" aria-hidden="true" />
                          ) : (
                            <CheckCircle2 className="size-3.5" aria-hidden="true" />
                          )}
                          {isVerified ? "Mark as pending" : "Mark as verified"}
                        </Button>

                        <label className="flex items-center gap-1.5 text-xs cursor-pointer">
                          <input
                            type="checkbox"
                            checked={currentOriginalSeen}
                            onChange={() =>
                              handleToggleOriginalSeen(doc.id, currentOriginalSeen)
                            }
                            className="accent-primary"
                            aria-label={`Original document for "${doc.title}" seen`}
                          />
                          Original seen at office
                        </label>
                      </div>
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          )}
        </>
      )}
    </PageContainer>
  );
}
