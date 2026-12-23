import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { CalendarClock, CheckCircle2 } from "lucide-react";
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
import { EmptyState } from "@/components/common/empty-state";
import { ConfirmationDialog } from "@/components/common/confirmation-dialog";
import { FormField } from "@/features/applications/form-field";
import {
  useAppointmentSchedule,
  useCreateAppointmentSchedule,
  useUpdateAppointmentSchedule,
} from "@/features/appointments/use-appointments";
import { describeAppointmentError } from "@/features/appointments/appointment-errors";
import type { AppointmentSchedulePayload } from "@/services/appointments";
import { WEEKDAY_LABELS, type WeekdayNumber } from "@/types/appointments-api";

const ALL_WEEKDAYS: WeekdayNumber[] = [0, 1, 2, 3, 4, 5, 6];

const HHMM = /^\d{2}:\d{2}$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

const ScheduleFormSchema = z
  .object({
    name: z.string().trim().min(1, "Schedule name is required."),
    office_location: z.string(),
    start_time: z
      .string()
      .regex(HHMM, "Opening time must be in HH:MM format."),
    end_time: z
      .string()
      .regex(HHMM, "Closing time must be in HH:MM format."),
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
      .regex(ISO_DATE, "Date must be in YYYY-MM-DD format."),
    effective_to: z
      .string()
      .refine(
        (v) => v === "" || ISO_DATE.test(v),
        "Date must be in YYYY-MM-DD format.",
      ),
  })
  .refine((v) => v.end_time > v.start_time, {
    path: ["end_time"],
    message: "Closing time must be after opening time.",
  })
  .refine((v) => v.effective_to === "" || v.effective_to >= v.effective_from, {
    path: ["effective_to"],
    message: "End date cannot be before the start date.",
  });

type ScheduleFormValues = z.infer<typeof ScheduleFormSchema>;

const DEFAULT_FORM_VALUES: ScheduleFormValues = {
  name: "",
  office_location: "",
  start_time: "08:30",
  end_time: "16:30",
  slot_duration_minutes: "30",
  default_capacity: "3",
  effective_from: "",
  effective_to: "",
};

/**
 * Manager appointment schedule configuration page.
 *
 * Loads the active schedule and lets a manager create one (when the backend
 * reports none) or edit the existing one. Both actions call the live API
 * (docs/API/API_CONTRACT.md §13.6): POST /api/appointments/schedule/ to create
 * and PATCH /api/appointments/schedule/{id}/ to update. Deactivating an active
 * schedule is confirmed first, since it stops new bookings. Backend validation
 * is authoritative — a failed request never shows a success message.
 */
export function ManagerSchedulePage() {
  const { data, isPending, isError, error, refetch } = useAppointmentSchedule();
  const create = useCreateAppointmentSchedule();
  const update = useUpdateAppointmentSchedule();

  // Working-day selection is derived from the loaded schedule unless the
  // manager changes it in this session. Deriving (rather than copying into
  // state on first render) keeps the checkboxes in sync once the query
  // resolves, which previously showed stale defaults.
  const [daysOverride, setDaysOverride] = useState<WeekdayNumber[] | null>(null);
  const selectedDays = daysOverride ?? data?.working_days ?? [0, 1, 2, 3, 4];
  // Active-status management follows the same derive-then-override pattern.
  const [activeOverride, setActiveOverride] = useState<boolean | null>(null);
  const activeValue = activeOverride ?? data?.is_active ?? true;

  const [daysError, setDaysError] = useState<string | null>(null);
  const [confirmDeactivateOpen, setConfirmDeactivateOpen] = useState(false);
  const [pendingPayload, setPendingPayload] =
    useState<AppointmentSchedulePayload | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ScheduleFormValues>({
    resolver: zodResolver(ScheduleFormSchema),
    defaultValues: DEFAULT_FORM_VALUES,
    ...(data
      ? {
          values: {
            name: data.name,
            office_location: data.office_location,
            start_time: data.start_time.slice(0, 5),
            end_time: data.end_time.slice(0, 5),
            slot_duration_minutes: String(data.slot_duration_minutes),
            default_capacity: String(data.default_capacity),
            effective_from: data.effective_from,
            effective_to: data.effective_to ?? "",
          },
        }
      : {}),
  });

  const isMutating = create.isPending || update.isPending;

  const successMessage =
    (create.isSuccess && "Schedule created and slots generated.") ||
    (update.isSuccess && "Schedule updated.") ||
    null;
  const saveError = create.error ?? update.error;

  function toggleDay(day: WeekdayNumber) {
    setDaysError(null);
    setDaysOverride((prev) => {
      const base = prev ?? data?.working_days ?? [];
      return base.includes(day)
        ? base.filter((d) => d !== day)
        : [...base, day];
    });
  }

  function buildPayload(values: ScheduleFormValues): AppointmentSchedulePayload {
    const effectiveTo = values.effective_to.trim();
    return {
      name: values.name.trim(),
      office_location: values.office_location.trim(),
      working_days: [...selectedDays].sort((a, b) => a - b),
      start_time: values.start_time,
      end_time: values.end_time,
      slot_duration_minutes: Number.parseInt(values.slot_duration_minutes, 10),
      default_capacity: Number.parseInt(values.default_capacity, 10),
      effective_from: values.effective_from,
      effective_to: effectiveTo === "" ? null : effectiveTo,
      is_active: activeValue,
    };
  }

  async function performSave(payload: AppointmentSchedulePayload) {
    try {
      if (data) {
        await update.mutateAsync({ scheduleId: data.id, ...payload });
      } else {
        await create.mutateAsync(payload);
      }
      // Let the derived day/active state follow the freshly saved server data.
      setDaysOverride(null);
      setActiveOverride(null);
    } catch {
      // Failure is surfaced through create.error / update.error.
    }
  }

  function onSubmit(values: ScheduleFormValues) {
    if (selectedDays.length === 0) {
      setDaysError("Select at least one working day.");
      return;
    }
    setDaysError(null);
    const payload = buildPayload(values);
    // Turning an active schedule off stops new bookings, so confirm it first.
    if (data && data.is_active && payload.is_active === false) {
      setPendingPayload(payload);
      setConfirmDeactivateOpen(true);
      return;
    }
    void performSave(payload);
  }

  function handleConfirmDeactivate() {
    const payload = pendingPayload;
    setConfirmDeactivateOpen(false);
    setPendingPayload(null);
    if (payload) {
      void performSave(payload);
    }
  }

  function handleDiscard() {
    reset();
    setDaysOverride(null);
    setActiveOverride(null);
    setDaysError(null);
  }

  const showForm = !isPending && !isError;
  const submitLabel = isMutating
    ? data
      ? "Saving…"
      : "Creating…"
    : data
      ? "Save schedule"
      : "Create schedule";

  return (
    <PageContainer
      title="Appointment schedule"
      description="Configure office working days, hours, slot duration, and capacity."
    >
      {isPending && <LoadingIndicator label="Loading schedule…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load appointment schedule"
          message={error instanceof Error ? error.message : undefined}
          onRetry={() => void refetch()}
        />
      )}

      {data === null && (
        <EmptyState
          icon={CalendarClock}
          title="No schedule configured"
          description="This office has no appointment schedule yet. Create one below to start generating bookable slots."
        />
      )}

      {successMessage && (
        <Card
          className="border-success/30 bg-success/5"
          role="status"
          data-testid="schedule-save-success"
        >
          <CardContent className="flex items-center gap-3 pt-4">
            <CheckCircle2 className="size-5 text-success" aria-hidden="true" />
            <p className="text-sm font-medium">{successMessage}</p>
          </CardContent>
        </Card>
      )}

      {saveError && (
        <ErrorDisplay
          title="Schedule could not be saved"
          message={describeAppointmentError(saveError)}
        />
      )}

      {showForm && (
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
                    disabled={isMutating}
                    {...register("name")}
                  />
                </FormField>
                <FormField
                  id="sched-location"
                  label="Office location"
                  error={errors.office_location?.message}
                >
                  <Input
                    id="sched-location"
                    disabled={isMutating}
                    {...register("office_location")}
                  />
                </FormField>
                <div className="flex items-center gap-2">
                  <input
                    id="sched-active"
                    type="checkbox"
                    className="accent-primary"
                    checked={activeValue}
                    disabled={isMutating}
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
              <CardContent className="flex flex-col gap-2">
                <fieldset>
                  <legend className="sr-only">Working days</legend>
                  <div
                    className="flex flex-wrap gap-2"
                    role="group"
                    aria-label="Working days"
                  >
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
                          disabled={isMutating}
                          onChange={() => toggleDay(day)}
                          aria-label={WEEKDAY_LABELS[day]}
                        />
                        {WEEKDAY_LABELS[day].slice(0, 3)}
                      </label>
                    ))}
                  </div>
                </fieldset>
                {daysError && (
                  <p className="text-sm text-destructive" role="alert">
                    {daysError}
                  </p>
                )}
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
                    disabled={isMutating}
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
                    disabled={isMutating}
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
                    disabled={isMutating}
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
                    disabled={isMutating}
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
                    disabled={isMutating}
                    {...register("effective_from")}
                  />
                </FormField>

                <FormField
                  id="effective-to"
                  label="Effective to"
                  hint="YYYY-MM-DD (leave blank for open-ended)"
                  error={errors.effective_to?.message}
                >
                  <Input
                    id="effective-to"
                    type="date"
                    aria-invalid={!!errors.effective_to}
                    disabled={isMutating}
                    {...register("effective_to")}
                  />
                </FormField>
              </CardContent>
            </Card>

            <div className="flex gap-3">
              <Button
                type="submit"
                data-testid="save-schedule"
                disabled={isMutating}
              >
                {submitLabel}
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={isMutating}
                onClick={handleDiscard}
              >
                Discard changes
              </Button>
            </div>
          </div>
        </form>
      )}

      <ConfirmationDialog
        open={confirmDeactivateOpen}
        onOpenChange={setConfirmDeactivateOpen}
        title="Deactivate this schedule?"
        description="New appointments will stop being accepted until the schedule is reactivated. Existing bookings are kept."
        confirmLabel="Deactivate schedule"
        cancelLabel="Keep active"
        destructive
        onConfirm={handleConfirmDeactivate}
      />
    </PageContainer>
  );
}
