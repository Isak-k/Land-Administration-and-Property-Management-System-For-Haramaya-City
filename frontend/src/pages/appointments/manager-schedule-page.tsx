import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { FormField } from "@/features/applications/form-field";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { useAppointmentSchedule } from "@/features/appointments/use-appointments";
import { WEEKDAY_LABELS, type WeekdayNumber } from "@/types/appointments-api";

const ALL_WEEKDAYS: WeekdayNumber[] = [0, 1, 2, 3, 4, 5, 6];

const ScheduleFormSchema = z.object({
  name: z.string().min(1, "Schedule name is required."),
  office_location: z.string(),
  start_time: z
    .string()
    .regex(/^\d{2}:\d{2}$/, "Opening time must be in HH:MM format."),
  end_time: z
    .string()
    .regex(/^\d{2}:\d{2}$/, "Closing time must be in HH:MM format."),
  slot_duration_minutes: z
    .string()
    .min(1, "Slot duration is required.")
    .refine((v) => parseInt(v, 10) > 0, "Duration must be greater than 0."),
  default_capacity: z
    .string()
    .min(1, "Capacity is required.")
    .refine((v) => parseInt(v, 10) > 0, "Capacity must be at least 1."),
  effective_from: z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/, "Date must be in YYYY-MM-DD format."),
});

type ScheduleFormValues = z.infer<typeof ScheduleFormSchema>;

/**
 * Manager appointment schedule configuration page.
 *
 * Loads the existing schedule and allows the manager to edit it. The save
 * action is frontend-only until the agreed PATCH/POST endpoint exists.
 */
export function ManagerSchedulePage() {
  const { data, isPending, isError, refetch } = useAppointmentSchedule();
  const [saved, setSaved] = useState(false);
  // Working-day selection is derived from the loaded schedule unless the
  // manager changes it in this session. Deriving (rather than copying into
  // state on first render) keeps the checkboxes in sync once the query
  // resolves, which previously showed stale defaults.
  const [daysOverride, setDaysOverride] = useState<WeekdayNumber[] | null>(null);
  const selectedDays = daysOverride ?? data?.working_days ?? [0, 1, 2, 3, 4];
  // Active-status management follows the same derive-then-override pattern.
  const [activeOverride, setActiveOverride] = useState<boolean | null>(null);
  const activeValue = activeOverride ?? data?.is_active ?? true;

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ScheduleFormValues>({
    resolver: zodResolver(ScheduleFormSchema),
    values: data
      ? {
          name: data.name,
          office_location: data.office_location,
          start_time: data.start_time.slice(0, 5),
          end_time: data.end_time.slice(0, 5),
          slot_duration_minutes: String(data.slot_duration_minutes),
          default_capacity: String(data.default_capacity),
          effective_from: data.effective_from,
        }
      : undefined,
  });

  function toggleDay(day: WeekdayNumber) {
    setDaysOverride((prev) => {
      const base = prev ?? data?.working_days ?? [];
      return base.includes(day)
        ? base.filter((d) => d !== day)
        : [...base, day];
    });
  }

  function onSubmit(_values: ScheduleFormValues) {
    // Dev-only: no backend call. Displays save confirmation.
    setSaved(true);
    reset(_values);
  }

  return (
    <PageContainer
      title="Appointment schedule"
      description="Configure office working days, hours, slot duration, and capacity."
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading schedule…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load appointment schedule"
          onRetry={() => void refetch()}
        />
      )}

      {saved && (
        <Card
          className="border-success/30 bg-success/5"
          data-testid="schedule-save-notice"
        >
          <CardContent className="pt-4 text-sm">
            <strong>Development session only:</strong> Schedule changes have
            not been saved to the backend. Real save will use the agreed
            PUT /api/appointments/schedule/ endpoint.
          </CardContent>
        </Card>
      )}

      {data && (
        <form
          onSubmit={(e) => void handleSubmit(onSubmit)(e)}
          noValidate
          aria-label="Appointment schedule configuration"
        >
          <div className="flex flex-col gap-5">
            <Card>
              <CardHeader>
                <CardTitle>Schedule details</CardTitle>
                <CardDescription>
                  Name and location shown to officers when managing appointments.
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <FormField
                  id="sched-name"
                  label="Schedule name"
                  required
                  error={errors.name?.message}
                >
                  <Input
                    id="sched-name"
                    aria-required="true"
                    aria-invalid={!!errors.name}
                    {...register("name")}
                  />
                </FormField>
                <FormField id="sched-location" label="Office location" error={errors.office_location?.message}>
                  <Input id="sched-location" {...register("office_location")} />
                </FormField>
                <div className="flex items-center gap-2">
                  <input
                    id="sched-active"
                    type="checkbox"
                    className="accent-primary"
                    checked={activeValue}
                    onChange={(e) => setActiveOverride(e.target.checked)}
                  />
                  <label htmlFor="sched-active" className="text-sm">
                    Schedule is active (accepts new bookings)
                  </label>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Working days</CardTitle>
                <CardDescription>
                  Office will accept appointments on the selected days only.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <fieldset>
                  <legend className="sr-only">Working days</legend>
                  <div className="flex flex-wrap gap-2" role="group" aria-label="Working days">
                    {ALL_WEEKDAYS.map((day) => (
                      <label
                        key={day}
                        className={`cursor-pointer rounded-md border px-3 py-1.5 text-sm transition-colors focus-within:ring-2 focus-within:ring-ring/60 ${
                          selectedDays.includes(day)
                            ? "border-primary bg-primary/10 font-medium text-primary"
                            : "border-border bg-card text-muted-foreground hover:bg-muted/40"
                        }`}
                      >
                        <input
                          type="checkbox"
                          className="sr-only"
                          checked={selectedDays.includes(day)}
                          onChange={() => toggleDay(day)}
                          aria-label={WEEKDAY_LABELS[day]}
                        />
                        {WEEKDAY_LABELS[day].slice(0, 3)}
                      </label>
                    ))}
                  </div>
                </fieldset>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Office hours and slot settings</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <FormField
                  id="start-time"
                  label="Opening time (HH:MM)"
                  required
                  error={errors.start_time?.message}
                >
                  <Input
                    id="start-time"
                    type="time"
                    aria-required="true"
                    aria-invalid={!!errors.start_time}
                    {...register("start_time")}
                  />
                </FormField>

                <FormField
                  id="end-time"
                  label="Closing time (HH:MM)"
                  required
                  error={errors.end_time?.message}
                >
                  <Input
                    id="end-time"
                    type="time"
                    aria-required="true"
                    aria-invalid={!!errors.end_time}
                    {...register("end_time")}
                  />
                </FormField>

                <FormField
                  id="slot-duration"
                  label="Slot duration (minutes)"
                  required
                  error={errors.slot_duration_minutes?.message}
                >
                  <Input
                    id="slot-duration"
                    type="number"
                    min="1"
                    inputMode="numeric"
                    aria-required="true"
                    aria-invalid={!!errors.slot_duration_minutes}
                    {...register("slot_duration_minutes")}
                  />
                </FormField>

                <FormField
                  id="default-capacity"
                  label="Appointments per slot"
                  hint="Maximum concurrent bookings in one time slot."
                  required
                  error={errors.default_capacity?.message}
                >
                  <Input
                    id="default-capacity"
                    type="number"
                    min="1"
                    inputMode="numeric"
                    aria-required="true"
                    aria-invalid={!!errors.default_capacity}
                    {...register("default_capacity")}
                  />
                </FormField>

                <FormField
                  id="effective-from"
                  label="Effective from"
                  hint="YYYY-MM-DD"
                  required
                  error={errors.effective_from?.message}
                >
                  <Input
                    id="effective-from"
                    type="date"
                    aria-required="true"
                    aria-invalid={!!errors.effective_from}
                    {...register("effective_from")}
                  />
                </FormField>
              </CardContent>
            </Card>

            <div className="flex gap-3">
              <Button
                type="submit"
                data-testid="save-schedule"
              >
                Save schedule
              </Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  reset();
                  setSaved(false);
                  setDaysOverride(null);
                  setActiveOverride(null);
                }}
              >
                Discard changes
              </Button>
            </div>
          </div>
        </form>
      )}
    </PageContainer>
  );
}
