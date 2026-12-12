"""Office appointment scheduling.

``AppointmentSchedule`` captures how a manager configures office working
days/hours, appointment duration and capacity. ``AppointmentSlot`` is a
generated bookable slot. ``OfficeAppointment`` records a booking against a slot.
"""

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class AppointmentSchedule(TimeStampedModel):
    """Configuration of office working days, hours, duration and capacity."""

    name = models.CharField(max_length=150)
    office_location = models.CharField(max_length=255, blank=True)
    # Weekday numbers per Python's ``date.weekday()`` (Monday=0 ... Sunday=6).
    working_days = models.JSONField(
        default=list,
        help_text="List of weekday numbers (0=Monday ... 6=Sunday).",
    )
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_duration_minutes = models.PositiveIntegerField()
    default_capacity = models.PositiveIntegerField(
        help_text="Default number of appointments per slot.",
    )
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="appointment_schedules_created",
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")),
                name="schedule_end_after_start",
            ),
            models.CheckConstraint(
                condition=models.Q(slot_duration_minutes__gt=0),
                name="schedule_duration_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(default_capacity__gt=0),
                name="schedule_capacity_positive",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class AppointmentSlot(TimeStampedModel):
    """A bookable time window generated from an appointment schedule."""

    schedule = models.ForeignKey(
        AppointmentSchedule,
        on_delete=models.CASCADE,
        related_name="slots",
    )
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    capacity = models.PositiveIntegerField()
    booked_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["date", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "date", "start_time"],
                name="uniq_slot_per_schedule_datetime",
            ),
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")),
                name="slot_end_after_start",
            ),
            models.CheckConstraint(
                condition=models.Q(capacity__gt=0),
                name="slot_capacity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(booked_count__gte=0) & models.Q(booked_count__lte=models.F("capacity")),
                name="slot_booked_within_capacity",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.date} {self.start_time}-{self.end_time}"

    @property
    def remaining_capacity(self) -> int:
        return self.capacity - self.booked_count


class OfficeAppointmentStatus(models.TextChoices):
    BOOKED = "BOOKED", "Booked"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"
    NO_SHOW = "NO_SHOW", "No show"


class OfficeAppointment(TimeStampedModel):
    """A booking made by a registration officer (usually for a walk-in)."""

    slot = models.ForeignKey(
        AppointmentSlot,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="office_appointments",
    )
    booked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="office_appointments_booked",
    )
    purpose = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=16,
        choices=OfficeAppointmentStatus.choices,
        default=OfficeAppointmentStatus.BOOKED,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["slot", "status"], name="appt_slot_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.application} @ {self.slot}"
