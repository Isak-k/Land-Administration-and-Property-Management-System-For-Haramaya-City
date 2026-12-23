import { Link } from "react-router";
import { Settings } from "lucide-react";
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
import { EmptyState } from "@/components/common/empty-state";
import { AppointmentStatusBadge } from "@/features/appointments/appointment-status-badge";
import {
  useAllAppointments,
  useAppointmentSchedule,
} from "@/features/appointments/use-appointments";
import { CalendarClock } from "lucide-react";
import { WEEKDAY_LABELS, type WeekdayNumber } from "@/types/appointments-api";
import type { AppointmentSlot } from "@/types/appointments-api";

function formatSlot(slot: AppointmentSlot): string {
  const d = new Intl.DateTimeFormat("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(slot.date));
  return `${d}, ${slot.start_time}–${slot.end_time}`;
}

/**
 * Manager appointments overview page.
 *
 * Shows the current schedule summary and all booked appointments with a link
 * to the schedule configuration form.
 */
export function ManagerAppointmentsPage() {
  const schedule = useAppointmentSchedule();
  const allAppts = useAllAppointments();

  return (
    <PageContainer
      title="Appointments"
      description="Overview of office appointment schedule and all bookings."
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to="/appointments/schedule">
            <Settings className="size-4" aria-hidden="true" />
            Configure schedule
          </Link>
        </Button>
      }
    >
      {/* Schedule summary */}
      {schedule.isPending && <LoadingIndicator label="Loading schedule…" />}
      {schedule.isError && (
        <ErrorDisplay
          title="Could not load appointment schedule"
          message={schedule.error instanceof Error ? schedule.error.message : undefined}
          onRetry={() => void schedule.refetch()}
        />
      )}
      {schedule.data === null && (
        <EmptyState
          icon={CalendarClock}
          title="No active schedule"
          description="Configure an appointment schedule to open office slots for booking."
          action={
            <Button asChild variant="outline" size="sm">
              <Link to="/appointments/schedule">Configure schedule</Link>
            </Button>
          }
        />
      )}
      {schedule.data && (
        <Card data-testid="schedule-summary">
          <CardHeader>
            <CardTitle>{schedule.data.name}</CardTitle>
            {schedule.data.office_location && (
              <CardDescription>{schedule.data.office_location}</CardDescription>
            )}
          </CardHeader>
          <CardContent className="grid gap-2 text-sm sm:grid-cols-2">
            <div>
              <span className="text-muted-foreground">Working days: </span>
              <span className="font-medium">
                {schedule.data.working_days
                  .map((d) => WEEKDAY_LABELS[d as WeekdayNumber].slice(0, 3))
                  .join(", ")}
              </span>
            </div>
            <div>
              <span className="text-muted-foreground">Hours: </span>
              <span className="font-medium">
                {schedule.data.start_time.slice(0, 5)} – {schedule.data.end_time.slice(0, 5)}
              </span>
            </div>
            <div>
              <span className="text-muted-foreground">Slot duration: </span>
              <span className="font-medium">{schedule.data.slot_duration_minutes} minutes</span>
            </div>
            <div>
              <span className="text-muted-foreground">Capacity per slot: </span>
              <span className="font-medium">{schedule.data.default_capacity}</span>
            </div>
          </CardContent>
        </Card>
      )}

      {/* All appointments */}
      {allAppts.isPending && <LoadingIndicator label="Loading appointments…" />}
      {allAppts.isError && (
        <ErrorDisplay
          title="Could not load appointments"
          message={allAppts.error instanceof Error ? allAppts.error.message : undefined}
          onRetry={() => void allAppts.refetch()}
        />
      )}
      {allAppts.data && allAppts.data.results.length === 0 && (
        <EmptyState icon={CalendarClock} title="No appointments booked yet" />
      )}
      {allAppts.data && allAppts.data.results.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>All appointments</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto">
              <table className="w-full text-sm" role="table" aria-label="All appointments">
                <thead>
                  <tr className="border-b border-border text-left">
                    <th className="pb-2 pr-4 font-semibold text-muted-foreground">Slot</th>
                    <th className="pb-2 pr-4 font-semibold text-muted-foreground">Application</th>
                    <th className="pb-2 pr-4 hidden sm:table-cell font-semibold text-muted-foreground">Applicant</th>
                    <th className="pb-2 font-semibold text-muted-foreground">Status</th>
                    <th className="pb-2 font-semibold text-muted-foreground">Details</th>
                  </tr>
                </thead>
                <tbody>
                  {allAppts.data.results.map((appt) => (
                    <tr key={appt.id} className="border-b border-border last:border-0">
                      <td className="py-2 pr-4 text-xs">{formatSlot(appt.slot)}</td>
                      <td className="py-2 pr-4 font-mono text-xs">{appt.application_reference}</td>
                      <td className="py-2 pr-4 hidden sm:table-cell">{appt.primary_applicant_name ?? "—"}</td>
                      <td className="py-2"><AppointmentStatusBadge status={appt.status} /></td>
                      <td className="py-2">
                        <Link
                          to={`/appointments/${appt.id}`}
                          className="text-xs font-medium text-primary hover:underline"
                        >
                          View
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </PageContainer>
  );
}
