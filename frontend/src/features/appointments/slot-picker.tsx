import { cn } from "@/lib/utils";
import type { AppointmentSlot } from "@/types/appointments-api";

interface SlotPickerProps {
  slots: AppointmentSlot[];
  selected: AppointmentSlot | null;
  onSelect: (slot: AppointmentSlot) => void;
}

/**
 * Grid of bookable time slots for a chosen date. Full slots are shown but
 * disabled; available slots are selectable. No booking action is taken here —
 * the caller handles confirmation.
 */
export function SlotPicker({ slots, selected, onSelect }: SlotPickerProps) {
  if (slots.length === 0) {
    return (
      <p className="text-sm text-muted-foreground" data-testid="slots-empty">
        No appointment slots found for the selected date.
      </p>
    );
  }

  // Group by date for display
  const byDate = slots.reduce<Record<string, AppointmentSlot[]>>((acc, slot) => {
    const { date } = slot;
    return { ...acc, [date]: [...(acc[date] ?? []), slot] };
  }, {});

  return (
    <div className="flex flex-col gap-4" data-testid="slot-picker">
      {Object.entries(byDate).map(([date, daySlots]) => (
        <div key={date}>
          <p className="mb-2 text-xs font-semibold text-muted-foreground uppercase tracking-wide">
            {new Intl.DateTimeFormat("en-GB", {
              weekday: "long",
              day: "numeric",
              month: "short",
            }).format(new Date(date))}
          </p>
          <div
            className="grid gap-2"
            style={{ gridTemplateColumns: "repeat(auto-fill, minmax(120px,1fr))" }}
            role="radiogroup"
            aria-label={`Slots for ${date}`}
          >
            {daySlots.map((slot) => {
              const full = slot.remaining_capacity === 0;
              const isSelected = selected?.id === slot.id;
              return (
                <button
                  key={slot.id}
                  type="button"
                  role="radio"
                  aria-checked={isSelected}
                  aria-label={`${slot.start_time}–${slot.end_time}, ${slot.remaining_capacity} of ${slot.capacity} remaining`}
                  disabled={full}
                  onClick={() => onSelect(slot)}
                  className={cn(
                    "flex flex-col items-center rounded-lg border p-2 text-xs transition-colors",
                    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60",
                    full
                      ? "cursor-not-allowed border-muted bg-muted text-muted-foreground opacity-50"
                      : isSelected
                        ? "border-primary bg-primary/10 text-primary font-semibold"
                        : "border-border bg-card hover:bg-muted/40 text-foreground",
                  )}
                >
                  <span className="font-medium">{slot.start_time}</span>
                  <span className="text-muted-foreground">
                    {full ? "Full" : `${slot.remaining_capacity} left`}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
