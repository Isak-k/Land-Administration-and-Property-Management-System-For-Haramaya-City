import { useState } from "react";
import { Link, useParams } from "react-router";
import {
  ArrowLeft,
  CalendarClock,
  CheckCircle2,
  CalendarPlus,
  UserX,
  XCircle,
} from "lucide-react";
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
import { SlotPicker } from "@/features/appointments/slot-picker";
import { AppointmentStatusBadge } from "@/features/appointments/appointment-status-badge";
import {
  useAppointmentDetail,
  useAvailableSlots,
  useCancelAppointment,
  useCompleteAppointment,
  useMarkNoShowAppointment,
  useRescheduleAppointment,
} from "@/features/appointments/use-appointments";
import { describeAppointmentError } from "@/features/appointments/appointment-errors";
import { useAuth } from "@/auth/use-auth";
import type { AppointmentSlot } from "@/types/appointments-api";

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

const FIELD_CLASS =
  "flex h-9 w-full rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60";

/**
 * Appointment details page, reachable by applicants, Registration Officers,
 * and Managers. Every action calls the live lifecycle API
 * (docs/API/API_CONTRACT.md §13): reschedule, cancel (with an optional
 * reason), complete and no-show. Backend authorization is authoritative; the
 * UI only limits which actions a role sees.
 */
export function AppointmentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const appointmentId = id ?? "";
  const { role } = useAuth();
  const { data, isPending, isError, error, refetch } =
    useAppointmentDetail(id);

  const reschedule = useRescheduleAppointment();
  const cancel = useCancelAppointment();
  const complete = useCompleteAppointment();
  const noShow = useMarkNoShowAppointment();

  const [confirmCancelOpen, setConfirmCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState("");
  const [rescheduleDate, setRescheduleDate] = useState("");
  const [rescheduleSlot, setRescheduleSlot] = useState<AppointmentSlot | null>(
    null,
  );
  const rescheduleSlots = useAvailableSlots(rescheduleDate || undefined);

  const isStaff =
    role === "REGISTRATION_OFFICER" ||
    role === "MANAGER" ||
    role === "ADMINISTRATOR";
  const isBooked = data?.status === "BOOKED";

  const actionPending =
    reschedule.isPending ||
    cancel.isPending ||
    complete.isPending ||
    noShow.isPending;

  const successMessage =
    (cancel.isSuccess && "Appointment cancelled.") ||
    (complete.isSuccess && "Appointment marked completed.") ||
    (noShow.isSuccess && "Appointment marked no-show.") ||
    (reschedule.isSuccess && "Appointment rescheduled.") ||
    null;

  const actionError = cancel.error ?? complete.error ?? noShow.error ?? reschedule.error;

  async function handleReschedule() {
    if (!rescheduleSlot) return;
    try {
      await reschedule.mutateAsync({
        id: appointmentId,
        slot: rescheduleSlot.id,
      });
      setRescheduleSlot(null);
      setRescheduleDate("");
    } catch {
      // Failure is surfaced through reschedule.isError.
    }
  }

  function handleCancelConfirm() {
    const reason = cancelReason.trim();
    cancel.mutate({
      id: appointmentId,
      ...(reason !== "" ? { reason } : {}),
    });
    setConfirmCancelOpen(false);
    setCancelReason("");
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
          {successMessage && (
            <Card
              className="border-success/30 bg-success/5"
              role="status"
              data-testid="appointment-action-success"
            >
              <CardContent className="flex items-center gap-3 pt-4">
                <CheckCircle2 className="size-5 text-success" aria-hidden="true" />
                <p className="text-sm font-medium">{successMessage}</p>
              </CardContent>
            </Card>
          )}

          {actionError && (
            <ErrorDisplay
              title="Action could not be completed"
              message={describeAppointmentError(actionError)}
            />
          )}

          <Card>
            <CardHeader>
              <div className="flex items-start justify-between gap-3">
                <CardTitle className="flex items-center gap-2">
                  <CalendarClock className="size-4" aria-hidden="true" />
                  {data.slot.date}, {data.slot.start_time}–{data.slot.end_time}
                </CardTitle>
                <AppointmentStatusBadge status={data.status} />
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
                {isStaff && (
                  <DetailRow
                    label="Booked by"
                    value={data.booked_by_name ?? "—"}
                  />
                )}
                <DetailRow label="Purpose" value={data.purpose} />
                {isStaff && (
                  <DetailRow label="Notes" value={data.notes ?? ""} />
                )}
                <DetailRow
                  label="Booked at"
                  value={data.created_at.slice(0, 10)}
                />
              </dl>
            </CardContent>
          </Card>

          {isBooked && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CalendarPlus className="size-4" aria-hidden="true" />
                  Reschedule appointment
                </CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="reschedule-date" className="text-sm font-medium">
                    New date
                  </label>
                  <input
                    id="reschedule-date"
                    type="date"
                    className={FIELD_CLASS}
                    value={rescheduleDate}
                    disabled={actionPending}
                    onChange={(e) => {
                      setRescheduleDate(e.target.value);
                      setRescheduleSlot(null);
                    }}
                  />
                </div>

                {!rescheduleDate && (
                  <p className="text-sm text-muted-foreground" data-testid="reschedule-need-date">
                    Select a date to see available time slots.
                  </p>
                )}
                {rescheduleDate && rescheduleSlots.isPending && (
                  <LoadingIndicator label="Loading available slots…" />
                )}
                {rescheduleDate && rescheduleSlots.isError && (
                  <ErrorDisplay
                    title="Could not load slots"
                    message={
                      rescheduleSlots.error instanceof Error
                        ? rescheduleSlots.error.message
                        : undefined
                    }
                    onRetry={() => void rescheduleSlots.refetch()}
                  />
                )}
                {rescheduleDate && rescheduleSlots.data && (
                  <SlotPicker
                    slots={rescheduleSlots.data}
                    selected={rescheduleSlot}
                    onSelect={setRescheduleSlot}
                  />
                )}

                <div>
                  <Button
                    type="button"
                    disabled={!rescheduleSlot || actionPending}
                    onClick={() => void handleReschedule()}
                    data-testid="confirm-reschedule"
                  >
                    {reschedule.isPending ? "Rescheduling…" : "Confirm reschedule"}
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}

          {isBooked && (
            <Card>
              <CardHeader>
                <CardTitle>Manage status</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="flex flex-wrap gap-2">
                  {isStaff && (
                    <>
                      <Button
                        type="button"
                        size="sm"
                        disabled={actionPending}
                        onClick={() => complete.mutate({ id: appointmentId })}
                        data-testid="mark-completed"
                      >
                        <CheckCircle2 className="size-3.5" aria-hidden="true" />
                        {complete.isPending ? "Completing…" : "Mark completed"}
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={actionPending}
                        onClick={() => noShow.mutate({ id: appointmentId })}
                        data-testid="mark-no-show"
                      >
                        <UserX className="size-3.5" aria-hidden="true" />
                        {noShow.isPending ? "Saving…" : "Mark no-show"}
                      </Button>
                    </>
                  )}
                  <Button
                    type="button"
                    size="sm"
                    variant="destructive"
                    disabled={actionPending}
                    onClick={() => setConfirmCancelOpen(true)}
                    data-testid="open-cancel-dialog"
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
        description="The slot will be released. This action cannot be undone."
        confirmLabel="Cancel appointment"
        cancelLabel="Keep"
        destructive
        onConfirm={handleCancelConfirm}
      >
        <div className="flex flex-col gap-1.5">
          <label htmlFor="cancel-reason" className="text-sm font-medium">
            Reason (optional)
          </label>
          <textarea
            id="cancel-reason"
            rows={3}
            className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
            placeholder="Add a short reason for cancelling…"
            value={cancelReason}
            onChange={(e) => setCancelReason(e.target.value)}
          />
        </div>
      </ConfirmationDialog>
    </PageContainer>
  );
}
