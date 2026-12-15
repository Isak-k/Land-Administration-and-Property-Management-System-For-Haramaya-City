import { useState } from "react";
import { Link } from "react-router";
import { CalendarClock, UserPlus } from "lucide-react";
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
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { SlotPicker } from "@/features/appointments/slot-picker";
import { AppointmentStatusBadge } from "@/features/appointments/appointment-status-badge";
import {
  useAllAppointments,
  useAvailableSlots,
} from "@/features/appointments/use-appointments";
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
 * Registration Officer appointment management page.
 *
 * Shows all booked appointments and allows the officer to book a slot on
 * behalf of a walk-in applicant. All actions are frontend-only until the
 * agreed endpoint exists.
 */
export function OfficerAppointmentsPage() {
  const allAppts = useAllAppointments();
  const [bookingMode, setBookingMode] = useState(false);
  const [selectedSlot, setSelectedSlot] = useState<AppointmentSlot | null>(null);
  const [selectedDate, setSelectedDate] = useState<string>("");
  const [walkinRef, setWalkinRef] = useState("");
  const [bookedNotice, setBookedNotice] = useState<string | null>(null);
  const slots = useAvailableSlots(selectedDate || undefined);

  function handleBook() {
    if (!selectedSlot) return;
    setBookedNotice(
      `Booked ${selectedSlot.start_time}–${selectedSlot.end_time} on ${selectedSlot.date}${walkinRef ? ` for application ${walkinRef}` : ""} (dev session only).`,
    );
    setBookingMode(false);
    setSelectedSlot(null);
    setWalkinRef("");
  }

  return (
    <PageContainer
      title="Office appointments"
      description="All booked office appointments. Use the form below to book a slot for a walk-in applicant."
    >
      <MockDataNotice />

      {/* All appointments */}
      <section aria-labelledby="all-appts-heading">
        <h2 id="all-appts-heading" className="mb-3 text-base font-semibold">
          Booked appointments
        </h2>
        {allAppts.isPending && <LoadingIndicator label="Loading appointments…" />}
        {allAppts.isError && (
          <ErrorDisplay title="Could not load appointments" onRetry={() => void allAppts.refetch()} />
        )}
        {allAppts.data && allAppts.data.results.length === 0 && (
          <EmptyState icon={CalendarClock} title="No appointments booked" />
        )}
        {allAppts.data && allAppts.data.results.length > 0 && (
          <Card>
            <CardContent className="pt-4">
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
      </section>

      {/* Walk-in booking notice */}
      {bookedNotice && (
        <Card
          className="border-success/30 bg-success/5"
          data-testid="officer-booking-dev-notice"
        >
          <CardContent className="pt-4 text-sm">
            <strong>Development session only:</strong> {bookedNotice}
          </CardContent>
        </Card>
      )}

      {/* Walk-in booking form */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <UserPlus className="size-4" aria-hidden="true" />
            Book for walk-in applicant
          </CardTitle>
          <CardDescription>
            Select a slot and optionally enter the application reference for
            the walk-in applicant. Booking is frontend-only until the agreed
            API endpoint is available.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!bookingMode ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => setBookingMode(true)}
              data-testid="open-officer-slot-picker"
            >
              Choose a slot
            </Button>
          ) : (
            <div className="flex flex-col gap-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="officer-slot-date" className="text-sm font-medium">Date</label>
                  <input
                    id="officer-slot-date"
                    type="date"
                    className="flex h-9 w-full rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
                    value={selectedDate}
                    onChange={(e) => { setSelectedDate(e.target.value); setSelectedSlot(null); }}
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="walkin-ref" className="text-sm font-medium">Application reference (optional)</label>
                  <input
                    id="walkin-ref"
                    type="text"
                    placeholder="APP-2026-…"
                    className="flex h-9 w-full rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
                    value={walkinRef}
                    onChange={(e) => setWalkinRef(e.target.value)}
                  />
                </div>
              </div>

              {slots.isPending && <LoadingIndicator label="Loading available slots…" />}
              {slots.isError && <ErrorDisplay title="Could not load slots" />}
              {slots.data && (
                <SlotPicker slots={slots.data} selected={selectedSlot} onSelect={setSelectedSlot} />
              )}

              <div className="flex gap-2">
                <Button type="button" disabled={!selectedSlot} onClick={handleBook} data-testid="officer-confirm-booking">
                  Book slot
                </Button>
                <Button type="button" variant="outline" onClick={() => { setBookingMode(false); setSelectedSlot(null); }}>
                  Cancel
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </PageContainer>
  );
}
