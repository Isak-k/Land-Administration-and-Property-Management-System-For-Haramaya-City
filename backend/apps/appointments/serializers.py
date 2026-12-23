"""Read and write serializers for the appointment management API.

The read surface exposes the active schedule, bookable slots and bookings (every
read field is ``read_only``). Writes are limited to the client-controlled
operations — configuring a schedule, creating a booking and rescheduling one —
each with its own narrow write serializer.

Two booking representations exist, mirroring the survey API: office staff see
the full record, while an applicant sees a restricted view that never leaks
internal office ``notes`` or the booking officer's identity.
"""

from __future__ import annotations

from rest_framework import serializers

from apps.applications.models import Application
from apps.applications.permissions import APPLICANT_OWNER_ROLES
from apps.appointments.models import (
    AppointmentSchedule,
    AppointmentSlot,
    OfficeAppointment,
)


def _primary_applicant_name(application: Application) -> str | None:
    """Return the display name of the application's primary applicant.

    Preferences the participant flagged ``is_primary``; otherwise the first
    applicant/joint-applicant participant. Witnesses, representatives and other
    roles never supply the name. Returns ``None`` when there is no applicant.
    """
    participant = (
        application.participants.filter(participant_role__in=APPLICANT_OWNER_ROLES)
        .select_related("person")
        .order_by("-is_primary", "id")
        .first()
    )
    if participant is None or participant.person is None:
        return None
    return participant.person.full_name


class AppointmentScheduleSerializer(serializers.ModelSerializer):
    """A manager-configured office timetable.

    ``created_by`` and the internal audit columns are not exposed; the schedule
    is configuration, not an identity-bearing record.
    """

    class Meta:
        model = AppointmentSchedule
        fields = [
            "id",
            "name",
            "office_location",
            "working_days",
            "start_time",
            "end_time",
            "slot_duration_minutes",
            "default_capacity",
            "effective_from",
            "effective_to",
            "is_active",
            "created_at",
        ]
        read_only_fields = fields


class AppointmentScheduleWriteSerializer(serializers.ModelSerializer):
    """Write shape for configuring a schedule (``POST`` / ``PATCH`` schedule).

    Accepts only the client-controlled configuration fields. ``created_by``,
    the primary key and the ``created_at``/``updated_at`` timestamps are
    server-controlled and excluded, so any such keys a client sends are ignored
    rather than trusted. Field-level validation gives clean 400s for bad office
    hours, a non-positive duration/capacity or a non-empty weekday list;
    cross-field and conflict rules (effective dates, overlapping active
    schedules, booked-slot preservation) are enforced in the workflow service,
    under the schedule lock.
    """

    working_days = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6),
        allow_empty=False,
        error_messages={
            "empty": "Select at least one working day.",
            "not_a_list": "Working days must be a list of weekday numbers.",
        },
    )

    class Meta:
        model = AppointmentSchedule
        fields = [
            "name",
            "office_location",
            "working_days",
            "start_time",
            "end_time",
            "slot_duration_minutes",
            "default_capacity",
            "effective_from",
            "effective_to",
            "is_active",
        ]
        extra_kwargs = {
            "slot_duration_minutes": {"min_value": 1},
            "default_capacity": {"min_value": 1},
        }

    def validate(self, attrs):
        # Partial-aware cross-field checks: fall back to the instance for PATCH.
        start_time = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end_time = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start_time is not None and end_time is not None and end_time <= start_time:
            raise serializers.ValidationError(
                {"end_time": ["The closing time must be after the opening time."]}
            )

        effective_from = attrs.get(
            "effective_from", getattr(self.instance, "effective_from", None)
        )
        effective_to = attrs.get("effective_to", getattr(self.instance, "effective_to", None))
        if (
            effective_from is not None
            and effective_to is not None
            and effective_to < effective_from
        ):
            raise serializers.ValidationError(
                {"effective_to": ["The effective end date cannot precede the start date."]}
            )
        return attrs


class AppointmentSlotSerializer(serializers.ModelSerializer):
    """A bookable window, with its schedule's name and remaining capacity."""

    schedule_id = serializers.IntegerField(source="schedule.id", read_only=True)
    schedule_name = serializers.CharField(source="schedule.name", read_only=True)
    remaining_capacity = serializers.IntegerField(read_only=True)

    class Meta:
        model = AppointmentSlot
        fields = [
            "id",
            "schedule_id",
            "schedule_name",
            "date",
            "start_time",
            "end_time",
            "capacity",
            "booked_count",
            "remaining_capacity",
        ]
        read_only_fields = fields


class OfficeAppointmentSerializer(serializers.ModelSerializer):
    """Full representation of a booking for office staff."""

    slot = AppointmentSlotSerializer(read_only=True)
    application_id = serializers.IntegerField(read_only=True)
    application_reference = serializers.CharField(
        source="application.reference_number", read_only=True
    )
    primary_applicant_name = serializers.SerializerMethodField()
    booked_by_name = serializers.SerializerMethodField()

    class Meta:
        model = OfficeAppointment
        fields = [
            "id",
            "slot",
            "application_id",
            "application_reference",
            "primary_applicant_name",
            "booked_by_name",
            "purpose",
            "status",
            "notes",
            "created_at",
        ]
        read_only_fields = fields

    def get_primary_applicant_name(self, obj: OfficeAppointment) -> str | None:
        return _primary_applicant_name(obj.application)

    def get_booked_by_name(self, obj: OfficeAppointment) -> str | None:
        return obj.booked_by.full_name if obj.booked_by_id else None


class ApplicantOfficeAppointmentSerializer(serializers.ModelSerializer):
    """Restricted booking representation for the applicant who owns it.

    Deliberately excludes the internal ``notes`` field and the booking officer's
    identity (``booked_by_name``); applicants only ever see their own booking's
    purpose, status and slot.
    """

    slot = AppointmentSlotSerializer(read_only=True)
    application_id = serializers.IntegerField(read_only=True)
    application_reference = serializers.CharField(
        source="application.reference_number", read_only=True
    )
    primary_applicant_name = serializers.SerializerMethodField()

    class Meta:
        model = OfficeAppointment
        fields = [
            "id",
            "slot",
            "application_id",
            "application_reference",
            "primary_applicant_name",
            "purpose",
            "status",
            "created_at",
        ]
        read_only_fields = fields

    def get_primary_applicant_name(self, obj: OfficeAppointment) -> str | None:
        return _primary_applicant_name(obj.application)


class OfficeAppointmentCreateSerializer(serializers.ModelSerializer):
    """Write shape for creating a booking (``POST /api/appointments/``).

    Accepts only the four client-controlled fields. Everything else is
    server-derived: the booking identity (``booked_by``) comes from the
    authenticated account, ``status`` always starts as ``BOOKED`` and the slot's
    ``booked_count`` is managed inside the atomic booking transaction. Any extra
    keys a client sends (``booked_by``, ``status``, ``booked_count``, audit
    fields, timestamps) are simply ignored rather than trusted.
    """

    purpose = serializers.CharField(max_length=255)
    notes = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = OfficeAppointment
        fields = ["slot", "application", "purpose", "notes"]


class OfficeAppointmentRescheduleSerializer(serializers.Serializer):
    """Write shape for rescheduling a booking (``PATCH /api/appointments/{id}/``).

    Accepts only the target ``slot`` and an optional free-text ``reason``. Every
    other appointment attribute — ``application``, ``booked_by``, ``status``, the
    slot's ``booked_count``, audit fields and timestamps — is server-controlled
    and cannot be set here; any such keys a client sends are simply ignored
    rather than trusted. A missing, non-numeric or unknown ``slot`` id is a 400.
    """

    slot = serializers.PrimaryKeyRelatedField(
        queryset=AppointmentSlot.objects.all(),
        error_messages={"does_not_exist": "This appointment slot does not exist."},
    )
    reason = serializers.CharField(
        required=False, allow_blank=True, max_length=255
    )
