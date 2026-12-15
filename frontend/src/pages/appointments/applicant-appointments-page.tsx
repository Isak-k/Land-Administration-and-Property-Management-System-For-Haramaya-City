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
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { SlotPicker } from "@/features/appointments/slot-picker";
import { AppointmentStatusBadge } from "@/features/appointments/appointment-status-badge";
import {
  useMyAppointments,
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
 * Applicant's appointment booking and history page.
 *
 * Shows existing appointments and a slot picker for booking a new one.
 * All interactions are frontend-only until the agreed POST /api/appointments/
 * endpoint exists; the UI says so.
 */
export function ApplicantAppointmentsPage() {
  const myAppts = useMyAppointments();
  const [bookingMode, setBookingMode] = useState(false);
  const [selectedSlot, setSelectedSlot] = useState<AppointmentSlot | null>(null);
  const [booked, setBooked] = useState<AppointmentSlot | null>(null);
  const [selectedDate, setSelectedDate] = useState<string>("");
  const slots = useAvailableSlots(selectedDate || undefined);

  function handleBook() {
    if (!selectedSlot) return;
    // Dev-only: no backend call; display a confirmation notice.
    setBooked(selectedSlot);
    setBookingMode(false);
    setSelectedSlot(null);
  }

  return (
    <PageContainer
      title="Office appointments"
      description="Your booked office appointments and upcoming available slots."
    >
      <MockDataNotice />

      {/* Existing appointments */}
      <section aria-labelledby="my-appointments-heading">
        <h2 id="my-appointments-heading" className="mb-3 text-base font-semibold">
          My appointments
        </h2>
        {myAppts.isPending && <LoadingIndicator label="Loading appointments…" />}
        {myAppts.isError && (
          <ErrorDisplay
            title="Could not load appointments"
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

      {/* Booking confirmation (dev only) */}
      {booked && (
        <Card
          className="border-success/30 bg-success/5"
          data-testid="booking-dev-notice"
        >
          <CardContent className="flex items-center gap-3 pt-4">
            <CheckCircle2 className="size-5 text-success" aria-hidden="true" />
            <div>
              <p className="text-sm font-medium">
                Appointment recorded (development session only)
              </p>
              <p className="text-xs text-muted-foreground">
                {formatSlot(booked)} — This booking has not been saved to the
                backend.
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
            Select a date and available time slot. Online applicants should
            bring original supporting documents. Booking is frontend-only until
            the agreed API endpoint is available.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!bookingMode ? (
            <Button
              type="button"
              onClick={() => setBookingMode(true)}
              data-testid="open-slot-picker"
            >
              <CalendarClock className="size-4" aria-hidden="true" />
              Choose a slot
            </Button>
          ) : (
            <div className="flex flex-col gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="slot-date" className="text-sm font-medium">
                  Select date
                </label>
                <input
                  id="slot-date"
                  type="date"
                  className="flex h-9 w-full max-w-xs rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
                  value={selectedDate}
                  onChange={(e) => {
                    setSelectedDate(e.target.value);
                    setSelectedSlot(null);
                  }}
                />
              </div>

              {slots.isPending && <LoadingIndicator label="Loading available slots…" />}
              {slots.isError && (
                <ErrorDisplay title="Could not load slots" />
              )}
              {slots.data && (
                <SlotPicker
                  slots={slots.data}
                  selected={selectedSlot}
                  onSelect={setSelectedSlot}
                />
              )}

              <div className="flex gap-2">
                <Button
                  type="button"
                  disabled={!selectedSlot}
                  onClick={handleBook}
                  data-testid="confirm-booking"
                >
                  Confirm booking
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setBookingMode(false);
                    setSelectedSlot(null);
                  }}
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
