import { useState } from "react";
import { Link } from "react-router";
import { CalendarClock, CheckCircle2 } from "lucide-react";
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
  useApplicationOptions,
  useAvailableSlots,
  useBookAppointment,
  useMyAppointments,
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
 * Applicant's appointment booking and history page.
 *
 * Shows existing appointments and a form to book a new one against the live
 * API (POST /api/appointments/). The applicant chooses one of their own
 * eligible applications, a date and an available slot.
 */
export function ApplicantAppointmentsPage() {
  const myAppts = useMyAppointments();
  const applications = useApplicationOptions();
  const book = useBookAppointment();

  const [bookingMode, setBookingMode] = useState(false);
  const [selectedSlot, setSelectedSlot] = useState<AppointmentSlot | null>(null);
  const [selectedDate, setSelectedDate] = useState<string>("");
  const [applicationId, setApplicationId] = useState<string>("");
  const [purpose, setPurpose] = useState<string>("");
  const [bookedSlot, setBookedSlot] = useState<AppointmentSlot | null>(null);

  const slots = useAvailableSlots(selectedDate || undefined);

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
      description="Your booked office appointments and upcoming available slots."
    >
      {/* Existing appointments */}
      <section aria-labelledby="my-appointments-heading">
        <h2 id="my-appointments-heading" className="mb-3 text-base font-semibold">
          My appointments
        </h2>
        {myAppts.isPending && <LoadingIndicator label="Loading appointments…" />}
        {myAppts.isError && (
          <ErrorDisplay
            title="Could not load appointments"
            message={
              myAppts.error instanceof Error ? myAppts.error.message : undefined
            }
            onRetry={() => void myAppts.refetch()}
          />
        )}
        {myAppts.data && myAppts.data.results.length === 0 && (
          <EmptyState
            icon={CalendarClock}
            title="No appointments yet"
            description="Book an office appointment to arrange document verification or to attend to your application in person."
          />
        )}
        {myAppts.data && myAppts.data.results.length > 0 && (
          <ul className="flex flex-col gap-3" role="list">
            {myAppts.data.results.map((appt) => (
              <li key={appt.id}>
                <Card>
                  <CardContent className="flex flex-col gap-2 pt-4">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-sm">
                          {formatSlot(appt.slot)}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          Application: {appt.application_reference}
                        </p>
                        {appt.purpose && (
                          <p className="text-xs text-muted-foreground">
                            Purpose: {appt.purpose}
                          </p>
                        )}
                      </div>
                      <AppointmentStatusBadge status={appt.status} />
                    </div>
                    <div>
                      <Link
                        to={`/appointments/${appt.id}`}
                        className="text-xs font-medium text-primary hover:underline"
                      >
                        View details
                      </Link>
                    </div>
                  </CardContent>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Booking confirmation */}
      {bookedSlot && (
        <Card
          className="border-success/30 bg-success/5"
          role="status"
          data-testid="booking-success"
        >
          <CardContent className="flex items-center gap-3 pt-4">
            <CheckCircle2 className="size-5 text-success" aria-hidden="true" />
            <div>
              <p className="text-sm font-medium">Appointment booked</p>
              <p className="text-xs text-muted-foreground">
                {formatSlot(bookedSlot)} — You will find it in “My appointments”.
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Book a new slot */}
      <Card>
        <CardHeader>
          <CardTitle>Book an appointment</CardTitle>
          <CardDescription>
            Select an application, a date and an available time slot. Online
            applicants should bring original supporting documents.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!bookingMode ? (
            <Button
              type="button"
              onClick={() => {
                setBookedSlot(null);
                setBookingMode(true);
              }}
              data-testid="open-slot-picker"
            >
              <CalendarClock className="size-4" aria-hidden="true" />
              Choose a slot
            </Button>
          ) : (
            <div className="flex flex-col gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="booking-application" className="text-sm font-medium">
                  Application
                </label>
                {applications.isPending && (
                  <LoadingIndicator label="Loading applications…" />
                )}
                {applications.isError && (
                  <ErrorDisplay
                    title="Could not load applications"
                    message={
                      applications.error instanceof Error
                        ? applications.error.message
                        : undefined
                    }
                    onRetry={() => void applications.refetch()}
                  />
                )}
                {applications.data &&
                  (bookableApplications.length === 0 ? (
                    <p
                      className="text-sm text-muted-foreground"
                      data-testid="no-bookable-applications"
                    >
                      You have no applications eligible for booking yet.
                    </p>
                  ) : (
                    <select
                      id="booking-application"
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
                <label htmlFor="booking-purpose" className="text-sm font-medium">
                  Purpose
                </label>
                <input
                  id="booking-purpose"
                  type="text"
                  className={FIELD_CLASS}
                  placeholder="e.g. Document verification"
                  value={purpose}
                  onChange={(e) => setPurpose(e.target.value)}
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="slot-date" className="text-sm font-medium">
                  Select date
                </label>
                <input
                  id="slot-date"
                  type="date"
                  className={FIELD_CLASS}
                  value={selectedDate}
                  onChange={(e) => {
                    setSelectedDate(e.target.value);
                    setSelectedSlot(null);
                  }}
                />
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
                  message={
                    slots.error instanceof Error ? slots.error.message : undefined
                  }
                  onRetry={() => void slots.refetch()}
                />
              )}
              {selectedDate && slots.data && (
                <SlotPicker
                  slots={slots.data}
                  selected={selectedSlot}
                  onSelect={setSelectedSlot}
                />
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
                  data-testid="confirm-booking"
                >
                  {book.isPending ? "Booking…" : "Confirm booking"}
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
