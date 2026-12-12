import { useState } from "react";
import { Link, useParams } from "react-router";
import { ArrowLeft, CheckCircle2, RotateCcw, XCircle } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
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
import { ConfirmationDialog } from "@/components/common/confirmation-dialog";
import { useApplicationDetail } from "@/features/applications/use-application-detail";
import { TERMINAL_STATUSES } from "@/types/application-api";

/** Decision action chosen by the manager. */
type DecisionType = "accept" | "reject" | "return";

const ReasonSchema = z.object({
  reason: z
    .string()
    .min(10, "Please provide a reason of at least 10 characters.")
    .max(2000, "Reason must be 2000 characters or fewer."),
});
type ReasonFormValues = z.infer<typeof ReasonSchema>;

interface DecisionResultState {
  decision: DecisionType;
  reason: string;
}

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
 * Manager decision page for a single application.
 *
 * The manager can accept, reject, or return the application for correction.
 * Reject and Return both require a reason. Each action is confirmed via a
 * dialog before proceeding. All decisions are frontend-only until the agreed
 * API endpoint exists; the page says so explicitly.
 *
 * IMPORTANT: Backend authorization is the actual gate. The frontend guard
 * (RequireRoles MANAGER) is a UX courtesy only.
 */
export function ManagerReviewPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isPending, isError, error, refetch } = useApplicationDetail(id);

  const [pendingDecision, setPendingDecision] = useState<DecisionType | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [decisionResult, setDecisionResult] = useState<DecisionResultState | null>(null);

  const {
    register,
    handleSubmit,
    reset: resetForm,
    formState: { errors },
  } = useForm<ReasonFormValues>({
    resolver: zodResolver(ReasonSchema),
  });

  function handleDecisionClick(decision: DecisionType) {
    if (decision === "accept") {
      setPendingDecision("accept");
      setConfirmOpen(true);
    } else {
      setPendingDecision(decision);
    }
  }

  function handleReasonSubmit(values: ReasonFormValues) {
    if (!pendingDecision) return;
    setPendingDecision(pendingDecision);
    setConfirmOpen(true);
    // Store reason in state so the dialog can confirm it.
    // We re-use pendingDecision but need the reason too:
    // keep it in a ref-like approach via a temporary holder.
    setPendingDecision(pendingDecision);
    // Merge the reason into state so we can display it in the confirmation.
    setDecisionResult({ decision: pendingDecision, reason: values.reason });
    setConfirmOpen(true);
  }

  function handleConfirm() {
    if (!pendingDecision) return;
    if (!decisionResult) {
      // accept path: no reason needed
      setDecisionResult({ decision: "accept", reason: "" });
    }
    setConfirmOpen(false);
    // The UI replaces the form with a dev notice; nothing is sent anywhere.
  }

  function handleCancel() {
    setConfirmOpen(false);
    setPendingDecision(null);
    if (decisionResult?.decision !== "accept") {
      setDecisionResult(null);
    }
  }

  const isDecided = !!decisionResult && !confirmOpen;
  const isTerminal = data
    ? TERMINAL_STATUSES.includes(data.status)
    : false;
  const canDecide = data && !isTerminal && !isDecided;

  const decisionLabels: Record<DecisionType, string> = {
    accept: "Accept",
    reject: "Reject",
    return: "Return for correction",
  };

  const confirmTitle: Record<DecisionType, string> = {
    accept: "Accept this application?",
    reject: "Reject this application?",
    return: "Return for correction?",
  };

  const confirmDesc: Record<DecisionType, string> = {
    accept:
      "Accepting will move this application forward. This action is frontend-only and not saved to the backend.",
    reject:
      "Rejecting will close this application. This action is frontend-only and not saved to the backend.",
    return:
      "The application will be returned to the applicant with the reason provided. This action is frontend-only and not saved to the backend.",
  };

  return (
    <PageContainer
      title="Application decision"
      description="Manager review — accept, reject, or return this application for correction."
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to="/applications/decide">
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
                <DetailRow label="Applicant" value={data.primary_applicant_name ?? "—"} />
                <DetailRow label="Submitted" value={formatDate(data.submitted_at)} />
                <DetailRow
                  label="Channel"
                  value={data.channel === "ONLINE" ? "Online" : "Walk-in"}
                />
                {data.participants.length > 0 && (
                  <DetailRow
                    label="Participants"
                    value={String(data.participants.length)}
                  />
                )}
                <DetailRow
                  label="Documents"
                  value={`${data.documents.length} attached`}
                />
              </dl>
            </CardContent>
          </Card>

          {/* Prior decision reason */}
          {data.decision_reason && (
            <Card>
              <CardHeader>
                <CardTitle>Previous decision note</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">{data.decision_reason}</p>
              </CardContent>
            </Card>
          )}

          {/* Decision complete notice */}
          {isDecided && decisionResult && (
            <Card className="border-success/30 bg-success/5" data-testid="decision-recorded-notice">
              <CardHeader>
                <CardTitle className="text-sm text-success">
                  Decision recorded (development session only)
                </CardTitle>
                <CardDescription>
                  Decision: <strong>{decisionLabels[decisionResult.decision]}</strong>.
                  {decisionResult.reason && ` Reason: "${decisionResult.reason}".`}{" "}
                  This is frontend-only and has not been saved to the backend.
                </CardDescription>
              </CardHeader>
            </Card>
          )}

          {/* Decision form */}
          {canDecide && (
            <Card>
              <CardHeader>
                <CardTitle>Record a decision</CardTitle>
                <CardDescription>
                  Reject and return actions require a written reason. Accept
                  does not. All decisions are frontend-only until the agreed
                  API endpoint is available.
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">

                {/* Reject / Return: show reason form when selected */}
                {(pendingDecision === "reject" || pendingDecision === "return") && (
                  <form
                    onSubmit={(e) => void handleSubmit(handleReasonSubmit)(e)}
                    noValidate
                    aria-label={`${decisionLabels[pendingDecision]} reason`}
                  >
                    <div className="flex flex-col gap-3">
                      <div className="flex flex-col gap-1.5">
                        <label
                          htmlFor="decision-reason"
                          className="text-sm font-medium"
                        >
                          {pendingDecision === "reject"
                            ? "Rejection reason"
                            : "Correction instructions"}
                          <span className="ml-1 text-destructive" aria-hidden="true">
                            *
                          </span>
                        </label>
                        <textarea
                          id="decision-reason"
                          rows={5}
                          className="flex w-full rounded-md border border-input bg-card px-3 py-2 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60 disabled:opacity-50 aria-invalid:border-destructive"
                          placeholder={
                            pendingDecision === "reject"
                              ? "Explain why the application is rejected…"
                              : "Describe what the applicant needs to correct before resubmitting…"
                          }
                          aria-required="true"
                          aria-invalid={!!errors.reason}
                          aria-describedby={errors.reason ? "reason-error" : undefined}
                          {...register("reason")}
                        />
                        {errors.reason && (
                          <p id="reason-error" role="alert" className="text-xs text-destructive">
                            {errors.reason.message}
                          </p>
                        )}
                      </div>
                      <div className="flex gap-2">
                        <Button type="submit" variant={pendingDecision === "reject" ? "destructive" : "default"}>
                          {decisionLabels[pendingDecision]}
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => {
                            setPendingDecision(null);
                            resetForm();
                          }}
                        >
                          Cancel
                        </Button>
                      </div>
                    </div>
                  </form>
                )}

                {/* Action buttons when no form shown */}
                {pendingDecision === null && (
                  <div
                    className="flex flex-wrap gap-2"
                    role="group"
                    aria-label="Decision actions"
                  >
                    <Button
                      type="button"
                      onClick={() => handleDecisionClick("accept")}
                      data-testid="btn-accept"
                    >
                      <CheckCircle2 className="size-4" aria-hidden="true" />
                      Accept
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => handleDecisionClick("return")}
                      data-testid="btn-return"
                    >
                      <RotateCcw className="size-4" aria-hidden="true" />
                      Return for correction
                    </Button>
                    <Button
                      type="button"
                      variant="destructive"
                      onClick={() => handleDecisionClick("reject")}
                      data-testid="btn-reject"
                    >
                      <XCircle className="size-4" aria-hidden="true" />
                      Reject
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {/* Terminal status notice */}
          {isTerminal && !isDecided && (
            <Card>
              <CardContent className="pt-4">
                <p className="text-sm text-muted-foreground">
                  This application has reached a final status and cannot be
                  further actioned.
                </p>
              </CardContent>
            </Card>
          )}

          {/* Confirmation dialog */}
          {pendingDecision && (
            <ConfirmationDialog
              open={confirmOpen}
              onOpenChange={(open) => {
                if (!open) handleCancel();
              }}
              title={confirmTitle[pendingDecision]}
              description={confirmDesc[pendingDecision]}
              confirmLabel={decisionLabels[pendingDecision]}
              destructive={pendingDecision === "reject"}
              onConfirm={handleConfirm}
            />
          )}
        </>
      )}
    </PageContainer>
  );
}
