import { Link, useParams } from "react-router";
import {
  AlertTriangle,
  ArrowLeft,
  FileText,
  User,
} from "lucide-react";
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
  PARTICIPANT_ROLE_LABELS,
  DOCUMENT_VERIFICATION_LABELS,
} from "@/types/application-api";

interface ApplicationDetailPageProps {
  /** Where the back button navigates; defaults to /applications. */
  backTo?: string;
  backLabel?: string;
  /** If true the correction-instructions card is shown when status is RETURNED_FOR_CORRECTION. */
  showCorrectionInstructions?: boolean;
}

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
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
 * Shared application detail page used by all roles.
 *
 * The `backTo` prop lets the caller specify the return route so the same
 * component can be embedded in both the applicant journey and the
 * officer/manager review flow.
 */
export function ApplicationDetailPage({
  backTo = "/applications",
  backLabel = "Back to applications",
  showCorrectionInstructions = false,
}: ApplicationDetailPageProps) {
  const { id } = useParams<{ id: string }>();
  const { data, isPending, isError, error, refetch } = useApplicationDetail(id);

  return (
    <PageContainer
      title="Application details"
      description="All information associated with this application record."
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to={backTo}>
            <ArrowLeft className="size-4" aria-hidden="true" />
            {backLabel}
          </Link>
        </Button>
      }
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading application details…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load application"
          message={error instanceof Error ? error.message : "An error occurred."}
          onRetry={() => void refetch()}
        />
      )}

      {data && (
        <>
          {/* Status + header card */}
          <Card>
            <CardHeader>
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle className="font-mono text-sm text-muted-foreground">
                    {data.reference_number}
                  </CardTitle>
                  <p className="mt-1 text-lg font-semibold">
                    {data.application_type_name}
                  </p>
                </div>
                <ApplicationStatusBadge status={data.status} />
              </div>
            </CardHeader>
            <CardContent>
              <dl className="flex flex-col gap-2">
                <DetailRow label="Channel" value={data.channel === "ONLINE" ? "Online (self-submitted)" : "Walk-in (assisted)"} />
                <DetailRow label="Submitted" value={formatDate(data.submitted_at)} />
                <DetailRow label="Created" value={formatDate(data.created_at)} />
                {data.created_by_name && (
                  <DetailRow label="Registered by" value={data.created_by_name} />
                )}
              </dl>
            </CardContent>
          </Card>

          {/* Correction instructions — applicant-visible */}
          {showCorrectionInstructions &&
            data.status === "RETURNED_FOR_CORRECTION" &&
            data.decision_reason && (
              <Card className="border-warning/40 bg-warning/5" data-testid="correction-instructions">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-sm text-warning">
                    <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
                    Correction required
                  </CardTitle>
                  <CardDescription className="text-warning/80">
                    Your application has been returned. Please address the
                    issue below, then resubmit.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-sm">{data.decision_reason}</p>
                </CardContent>
              </Card>
            )}

          {/* Participants */}
          {data.participants.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <User className="size-4" aria-hidden="true" />
                  Participants
                </CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                {data.participants.map((p) => (
                  <div
                    key={p.id}
                    className="rounded-lg border border-border bg-muted/30 p-4"
                  >
                    <div className="mb-2 flex items-center justify-between">
                      <p className="font-semibold">{p.person.full_name}</p>
                      <span className="text-xs text-muted-foreground">
                        {PARTICIPANT_ROLE_LABELS[p.participant_role]}
                        {p.is_primary && " (primary)"}
                      </span>
                    </div>
                    <dl className="grid gap-1.5 sm:grid-cols-2">
                      <DetailRow label="National ID" value={p.person.national_id ?? "—"} />
                      <DetailRow label="Sex" value={p.person.sex} />
                      <DetailRow label="Date of birth" value={p.person.date_of_birth ?? "—"} />
                      <DetailRow label="Phone" value={p.person.phone} />
                      <DetailRow label="Email" value={p.person.email} />
                      <DetailRow label="Address" value={p.person.address} />
                    </dl>
                    {p.remarks && (
                      <p className="mt-2 text-xs text-muted-foreground">
                        Note: {p.remarks}
                      </p>
                    )}
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {/* Documents */}
          {data.documents.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FileText className="size-4" aria-hidden="true" />
                  Supporting documents
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="flex flex-col gap-3" role="list">
                  {data.documents.map((doc) => (
                    <li
                      key={doc.id}
                      className="flex flex-col gap-1 rounded-lg border border-border p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-medium">{doc.title}</p>
                        <span
                          className="shrink-0 rounded-full px-2 py-0.5 text-xs font-medium border"
                          aria-label={`Verification: ${DOCUMENT_VERIFICATION_LABELS[doc.verification_status]}`}
                        >
                          {DOCUMENT_VERIFICATION_LABELS[doc.verification_status]}
                        </span>
                      </div>
                      {doc.requirement_name && (
                        <p className="text-xs text-muted-foreground">
                          Requirement: {doc.requirement_name}
                        </p>
                      )}
                      <p className="text-xs text-muted-foreground">
                        {doc.original_filename}
                        {doc.size_bytes != null && ` — ${(doc.size_bytes / 1024).toFixed(0)} KB`}
                      </p>
                      {doc.original_seen && (
                        <p className="text-xs text-success">
                          Original document verified at office.
                        </p>
                      )}
                      {doc.verified_by_name && (
                        <p className="text-xs text-muted-foreground">
                          Verified by {doc.verified_by_name}
                          {doc.verified_at ? ` on ${formatDate(doc.verified_at)}` : ""}
                        </p>
                      )}
                      {doc.remarks && (
                        <p className="text-xs text-muted-foreground">
                          Note: {doc.remarks}
                        </p>
                      )}
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}

          {/* Notes */}
          {data.notes && (
            <Card>
              <CardHeader>
                <CardTitle>Internal notes</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">{data.notes}</p>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </PageContainer>
  );
}
