import { useState } from "react";
import { Link } from "react-router";
import { CalendarClock, CheckCircle2, UserPlus } from "lucide-react";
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
import { SlotPicker } from "@/features/appointments/slot-picker";
import { AppointmentStatusBadge } from "@/features/appointments/appointment-status-badge";
import {
  useAllAppointments,
  useApplicationOptions,
  useAvailableSlots,
  useBookAppointment,
} from "@/features/appointments/use-appointments";
import { describeAppointmentError } from "@/features/appointments/appointment-errors";
import { isBookableApplicationStatus } from "@/services/application-lookup";
import type { AppointmentSlot } from "@/types/appointments-api";

const FIELD_CLASS =
  "flex h-9 w-full rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60";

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
 * Shows all booked appointments and lets the officer book a slot on behalf of
 * a walk-in applicant against the live API (POST /api/appointments/). The
 * officer searches the application queue by reference, picks an eligible
 * application, a date and an available slot.
 */
export function OfficerAppointmentsPage() {
  const allAppts = useAllAppointments();
  const book = useBookAppointment();

  const [bookingMode, setBookingMode] = useState(false);
  const [selectedSlot, setSelectedSlot] = useState<AppointmentSlot | null>(null);
  const [selectedDate, setSelectedDate] = useState<string>("");
  const [searchTerm, setSearchTerm] = useState("");
  const [applicationId, setApplicationId] = useState<string>("");
  const [purpose, setPurpose] = useState<string>("");
  const [bookedSlot, setBookedSlot] = useState<AppointmentSlot | null>(null);

  const slots = useAvailableSlots(selectedDate || undefined);
  // Office staff search the queue by reference; withhold the request until the
  // term is meaningful so an empty box never pulls the whole application list.
  const applications = useApplicationOptions(
    { search: searchTerm.trim() },
    searchTerm.trim().length >= 2,
  );

  const bookableApplications = (applications.data?.results ?? []).filter((a) =>
    isBookableApplicationStatus(a.status),
  );

  const canSubmit =
    Boolean(selectedSlot) &&
    applicationId !== "" &&
    purpose.trim() !== "" &&
    !book.isPending;

  function resetForm() {
    setBookingMode(false);
    setSelectedSlot(null);
    setSelectedDate("");
    setSearchTerm("");
    setApplicationId("");
    setPurpose("");
  }

  async function handleBook() {
    if (!selectedSlot || applicationId === "" || purpose.trim() === "") {
      return;
    }
    setBookedSlot(null);
    try {
      await book.mutateAsync({
        slot: selectedSlot.id,
        application: Number(applicationId),
        purpose: purpose.trim(),
      });
      setBookedSlot(selectedSlot);
      resetForm();
    } catch {
      // Failure is surfaced through book.isError below.
    }
  }

  return (
    <PageContainer
      title="Office appointments"
      description="All booked office appointments. Use the form below to book a slot for a walk-in applicant."
    >
      {/* All appointments */}
      <section aria-labelledby="all-appts-heading">
        <h2 id="all-appts-heading" className="mb-3 text-base font-semibold">
          Booked appointments
        </h2>
        {allAppts.isPending && <LoadingIndicator label="Loading appointments…" />}
        {allAppts.isError && (
          <ErrorDisplay
            title="Could not load appointments"
            message={allAppts.error instanceof Error ? allAppts.error.message : undefined}
            onRetry={() => void allAppts.refetch()}
          />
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

      {/* Booking confirmation */}
      {bookedSlot && (
        <Card
          className="border-success/30 bg-success/5"
          role="status"
          data-testid="officer-booking-success"
        >
          <CardContent className="flex items-center gap-3 pt-4">
            <CheckCircle2 className="size-5 text-success" aria-hidden="true" />
            <div>
              <p className="text-sm font-medium">Appointment booked</p>
              <p className="text-xs text-muted-foreground">
                {formatSlot(bookedSlot)} — the applicant will find it in their
                appointments.
              </p>
            </div>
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
            Find the applicant&apos;s application by reference, then choose a
            date and an available slot to book on their behalf.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!bookingMode ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setBookedSlot(null);
                setBookingMode(true);
              }}
              data-testid="open-officer-slot-picker"
            >
              Choose a slot
            </Button>
          ) : (
            <div className="flex flex-col gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="officer-application-search" className="text-sm font-medium">
                  Application reference
                </label>
                <input
                  id="officer-application-search"
                  type="text"
                  placeholder="Search by reference, e.g. APP-2026-…"
                  className={FIELD_CLASS}
                  value={searchTerm}
                  onChange={(e) => {
                    setSearchTerm(e.target.value);
                    setApplicationId("");
                  }}
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="officer-application" className="text-sm font-medium">
                  Application
                </label>
                {searchTerm.trim().length < 2 && (
                  <p className="text-sm text-muted-foreground" data-testid="officer-applications-prompt">
                    Enter at least two characters to search applications.
                  </p>
                )}
                {searchTerm.trim().length >= 2 && applications.isPending && (
                  <LoadingIndicator label="Searching applications…" />
                )}
                {searchTerm.trim().length >= 2 && applications.isError && (
                  <ErrorDisplay
                    title="Could not search applications"
                    message={
                      applications.error instanceof Error
                        ? applications.error.message
                        : undefined
                    }
                    onRetry={() => void applications.refetch()}
                  />
                )}
                {searchTerm.trim().length >= 2 &&
                  applications.data &&
                  (bookableApplications.length === 0 ? (
                    <p className="text-sm text-muted-foreground" data-testid="officer-no-applications">
                      No eligible applications match that reference.
                    </p>
                  ) : (
                    <select
                      id="officer-application"
                      className={FIELD_CLASS}
                      value={applicationId}
                      onChange={(e) => setApplicationId(e.target.value)}
                    >
                      <option value="">Select an application…</option>
                      {bookableApplications.map((app) => (
                        <option key={app.id} value={app.id}>
                          {app.reference_number} — {app.status_display}
                        </option>
                      ))}
                    </select>
                  ))}
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="officer-purpose" className="text-sm font-medium">
                  Purpose
                </label>
                <input
                  id="officer-purpose"
                  type="text"
                  placeholder="e.g. Walk-in document submission"
                  className={FIELD_CLASS}
                  value={purpose}
                  onChange={(e) => setPurpose(e.target.value)}
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="officer-slot-date" className="text-sm font-medium">Date</label>
                  <input
                    id="officer-slot-date"
                    type="date"
                    className={FIELD_CLASS}
                    value={selectedDate}
                    onChange={(e) => { setSelectedDate(e.target.value); setSelectedSlot(null); }}
                  />
                </div>
              </div>

              {!selectedDate && (
                <p className="text-sm text-muted-foreground" data-testid="slots-need-date">
                  Select a date to see available time slots.
                </p>
              )}
              {selectedDate && slots.isPending && (
                <LoadingIndicator label="Loading available slots…" />
              )}
              {selectedDate && slots.isError && (
                <ErrorDisplay
                  title="Could not load slots"
                  message={slots.error instanceof Error ? slots.error.message : undefined}
                  onRetry={() => void slots.refetch()}
                />
              )}
              {selectedDate && slots.data && (
                <SlotPicker slots={slots.data} selected={selectedSlot} onSelect={setSelectedSlot} />
              )}

              {book.isError && (
                <ErrorDisplay
                  title="Could not book appointment"
                  message={describeAppointmentError(book.error)}
                />
              )}

              <div className="flex gap-2">
                <Button
                  type="button"
                  disabled={!canSubmit}
                  onClick={() => void handleBook()}
                  data-testid="officer-confirm-booking"
                >
                  {book.isPending ? "Booking…" : "Book slot"}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  disabled={book.isPending}
                  onClick={resetForm}
                >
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
