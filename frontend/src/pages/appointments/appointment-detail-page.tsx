import { useState } from "react";
import { Link, useParams } from "react-router";
import { ArrowLeft, CalendarClock, CheckCircle2, UserX, XCircle } from "lucide-react";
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
import { ConfirmationDialog } from "@/components/common/confirmation-dialog";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { AppointmentStatusBadge } from "@/features/appointments/appointment-status-badge";
import { useAppointmentDetail } from "@/features/appointments/use-appointments";
import { useAuth } from "@/auth/use-auth";
import type { OfficeAppointmentStatus } from "@/types/appointments-api";

interface DetailRowProps {
  label: string;
  value: string;
}

function DetailRow({ label, value }: DetailRowProps) {
  return (
    <div className="flex gap-2 text-sm">
      <dt className="w-44 shrink-0 text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value || "—"}</dd>
    </div>
  );
}

/**
 * Appointment details page, reachable by applicants, Registration Officers,
 * and Managers. Officers and Managers can change the appointment status;
 * changes are held in this session only until the agreed endpoint exists.
 */
export function AppointmentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { role } = useAuth();
  const { data, isPending, isError, error, refetch } = useAppointmentDetail(id);

  const [statusOverride, setStatusOverride] =
    useState<OfficeAppointmentStatus | null>(null);
  const [notice, setNotice] = useState(false);
  const [confirmCancelOpen, setConfirmCancelOpen] = useState(false);

  const canManage = role === "REGISTRATION_OFFICER" || role === "MANAGER";
  const currentStatus = statusOverride ?? data?.status ?? "BOOKED";

  function applyStatus(next: OfficeAppointmentStatus) {
    setStatusOverride(next);
    setNotice(true);
  }

  return (
    <PageContainer
      title="Appointment details"
      description="Booked office appointment details and status."
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to="/appointments">
            <ArrowLeft className="size-4" aria-hidden="true" />
            Back to appointments
          </Link>
        </Button>
      }
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading appointment…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load appointment"
          message={error instanceof Error ? error.message : "An error occurred."}
          onRetry={() => void refetch()}
        />
      )}

      {data && (
        <>
          <Card>
            <CardHeader>
              <div className="flex items-start justify-between gap-3">
                <CardTitle className="flex items-center gap-2">
                  <CalendarClock className="size-4" aria-hidden="true" />
                  {data.slot.date}, {data.slot.start_time}–{data.slot.end_time}
                </CardTitle>
                <AppointmentStatusBadge status={currentStatus} />
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <dl className="flex flex-col gap-1.5">
                <DetailRow label="Schedule" value={data.slot.schedule_name} />
                <DetailRow
                  label="Application"
                  value={data.application_reference}
                />
                <DetailRow
                  label="Applicant"
                  value={data.primary_applicant_name ?? "—"}
                />
                <DetailRow label="Booked by" value={data.booked_by_name ?? "Self-booked"} />
                <DetailRow label="Purpose" value={data.purpose} />
                <DetailRow label="Notes" value={data.notes} />
                <DetailRow
                  label="Booked at"
                  value={data.created_at.slice(0, 10)}
                />
              </dl>
            </CardContent>
          </Card>

          {canManage && (
            <Card>
              <CardHeader>
                <CardTitle>Manage status</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                {notice && (
                  <p
                    className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
                    role="status"
                    data-testid="appointment-status-dev-notice"
                  >
                    <strong>Development notice:</strong> Status changes are
                    reflected in this session only and are not saved to the
                    backend.
                  </p>
                )}
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    disabled={currentStatus !== "BOOKED"}
                    onClick={() => applyStatus("COMPLETED")}
                  >
                    <CheckCircle2 className="size-3.5" aria-hidden="true" />
                    Mark completed
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={currentStatus !== "BOOKED"}
                    onClick={() => applyStatus("NO_SHOW")}
                  >
                    <UserX className="size-3.5" aria-hidden="true" />
                    Mark no-show
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="destructive"
                    disabled={currentStatus !== "BOOKED"}
                    onClick={() => setConfirmCancelOpen(true)}
                  >
                    <XCircle className="size-3.5" aria-hidden="true" />
                    Cancel appointment
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}

      <ConfirmationDialog
        open={confirmCancelOpen}
        onOpenChange={setConfirmCancelOpen}
        title="Cancel this appointment?"
        description="The slot will be released. This action cannot be undone in the development session."
        confirmLabel="Cancel appointment"
        cancelLabel="Keep"
        destructive
        onConfirm={() => {
          applyStatus("CANCELLED");
          setConfirmCancelOpen(false);
        }}
      />
    </PageContainer>
  );
}
