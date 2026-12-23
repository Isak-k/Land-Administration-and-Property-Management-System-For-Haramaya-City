"""Centralised appointment lifecycle rules.

Every ``OfficeAppointment`` mutation goes through one of the explicit
functions below — :func:`cancel`, :func:`complete`, :func:`no_show` and
:func:`reschedule` — which validate the change against the lifecycle::

    BOOKED -> CANCELLED | COMPLETED | NO_SHOW

``CANCELLED``, ``COMPLETED`` and ``NO_SHOW`` are terminal: an appointment cannot
be reopened and cannot move between terminal states. Only a cancellation
releases the slot's reserved capacity (exactly once, and never below zero);
completion and no-show leave capacity untouched because the appointment consumed
its reservation. :func:`reschedule` transfers the reservation from the current
slot to a new slot, decrementing the old slot and incrementing the target slot
exactly once each. An appointment never modifies its application's workflow
status.

Lock order is **AppointmentSlot(s) -> OfficeAppointment**: the slot rows (the
capacity bearers) are always locked before the appointment, and when more than
one slot is involved (reschedule) they are locked in ascending primary-key
order. A single slot is locked for cancel/complete/no-show. This matches the
booking path's ``AppointmentSlot -> Application`` order and leaves
``Application`` as the innermost lock everywhere, so no reverse acquisition —
and therefore no deadlock between booking, lifecycle and reschedule actions — is
possible (two opposing reschedules sort their slot ids before locking, so they
always acquire the shared slots in the same order).

The state change, the capacity change and the audit entry happen inside one
transaction: if the audit write fails, all of it rolls back. Views must never
mutate ``OfficeAppointment.status``, ``OfficeAppointment.slot`` or slot capacity
directly: they call this service so the rules (and their audit trail) stay in
one place.

Stage 5 adds schedule configuration (:func:`create_schedule`,
:func:`update_schedule`) and bounded, idempotent slot generation
(:func:`generate_slots`). These reuse the same discipline: every mutation is one
transaction with its audit rows, existing bookings are never invalidated, and
capacity is never rewritten for an already-generated slot.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.permissions import owns_application
from apps.appointments.models import (
    AppointmentSchedule,
    AppointmentSlot,
    OfficeAppointment,
    OfficeAppointmentStatus,
)
from apps.audit.services import log_activity

S = OfficeAppointmentStatus

# The audit entity label shared by every appointment ActivityLog row.
_ENTITY_TYPE = "OfficeAppointment"

# Per-event audit action labels, mirroring the Stage 2 ``appointment.booked``.
_ACTION_CANCELLED = "appointment.cancelled"
_ACTION_COMPLETED = "appointment.completed"
_ACTION_NO_SHOW = "appointment.no_show"
_ACTION_RESCHEDULED = "appointment.rescheduled"

# Terminal states: no outgoing lifecycle transitions.
TERMINAL_STATUSES = frozenset({S.CANCELLED, S.COMPLETED, S.NO_SHOW})

# Office roles that may cancel any BOOKED appointment.
_CANCEL_STAFF_ROLES = frozenset(
    {RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR}
)

# Office roles that may complete or mark an appointment no-show.
_LIFECYCLE_STAFF_ROLES = frozenset(
    {RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR}
)

# Office roles that may reschedule any BOOKED appointment.
_RESCHEDULE_STAFF_ROLES = frozenset(
    {RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR}
)


class AppointmentTransitionError(Exception):
    """Base class for appointment lifecycle-transition failures."""


class InvalidAppointmentTransitionError(AppointmentTransitionError):
    """The requested move is not allowed from the appointment's current state."""


class AppointmentTransitionForbiddenError(AppointmentTransitionError):
    """The move is allowed in principle, but this actor may not perform it."""


def _lock_rows(appointment: OfficeAppointment) -> tuple[AppointmentSlot, OfficeAppointment]:
    """Lock the slot then the appointment (``Slot -> Appointment`` order).

    The returned appointment is a *fresh* instance read under ``FOR UPDATE``; the
    caller must re-check status and authorization against it, never against the
    pre-lock instance it was handed.

    If the appointment was rescheduled in the window between the unlocked read
    and the lock, the locked slot no longer matches the appointment's slot. In
    that case we abort instead of adjusting capacity on a slot we never locked:
    the caller's transaction rolls back with no side effects.
    """
    slot = AppointmentSlot.objects.select_for_update().get(pk=appointment.slot_id)
    appointment = OfficeAppointment.objects.select_for_update().get(pk=appointment.pk)
    if appointment.slot_id != slot.pk:
        raise InvalidAppointmentTransitionError(
            "This appointment was rescheduled concurrently; please retry."
        )
    return slot, appointment


def _require_booked(appointment: OfficeAppointment, target: str) -> str:
    """Return the current status, or raise unless the appointment is ``BOOKED``.

    Terminal states are rejected explicitly so a repeated or stale action is a
    clear "cannot move" rather than a silent no-op.
    """
    from_status = appointment.status
    if from_status in TERMINAL_STATUSES:
        raise InvalidAppointmentTransitionError(
            f"This appointment is already {from_status} and cannot be changed."
        )
    if from_status != S.BOOKED:
        raise InvalidAppointmentTransitionError(
            f"Cannot move an appointment from {from_status} to {target}."
        )
    return from_status


def _ensure_can_cancel(appointment: OfficeAppointment, actor) -> None:
    """Raise unless ``actor`` may cancel ``appointment``.

    Office staff may cancel any appointment; an applicant only an appointment on
    an application they own — never another applicant's.
    """
    code = get_role_code(actor)
    if code in _CANCEL_STAFF_ROLES:
        return
    if code == RoleCode.APPLICANT and owns_application(actor, appointment.application):
        return
    raise AppointmentTransitionForbiddenError(
        "You may only cancel an appointment you own."
    )


def _ensure_lifecycle_staff(actor) -> None:
    """Raise unless ``actor`` holds an office role allowed to drive lifecycle."""
    if get_role_code(actor) not in _LIFECYCLE_STAFF_ROLES:
        raise AppointmentTransitionForbiddenError(
            "Only office staff may perform this action."
        )


def _ensure_can_reschedule(appointment: OfficeAppointment, actor) -> None:
    """Raise unless ``actor`` may reschedule ``appointment``.

    Office staff may reschedule any BOOKED appointment; an applicant only an
    appointment on an application they own — never another applicant's.
    """
    code = get_role_code(actor)
    if code in _RESCHEDULE_STAFF_ROLES:
        return
    if code == RoleCode.APPLICANT and owns_application(actor, appointment.application):
        return
    raise AppointmentTransitionForbiddenError(
        "You may only reschedule an appointment you own."
    )


def _apply(
    appointment: OfficeAppointment,
    slot: AppointmentSlot,
    to_status: str,
    actor,
    *,
    action: str,
    from_status: str,
    reason: str = "",
    release_capacity: bool = False,
) -> OfficeAppointment:
    """Apply the terminal status, adjust capacity and write the audit row.

    Runs inside the caller's transaction; the slot and appointment rows are
    already locked. ``release_capacity`` is set only for cancellation.
    """
    if release_capacity:
        # Release exactly once, floored at zero so ``booked_count`` can never
        # go negative (and so the model's 0<=count<=capacity check holds).
        slot.booked_count = max(slot.booked_count - 1, 0)
        slot.save(update_fields=["booked_count", "updated_at"])

    appointment.status = to_status
    update_fields = ["status", "updated_at"]
    reason = (reason or "").strip()
    if reason:
        # Cancellation reason is stored in the existing free-text notes field;
        # no new database column is introduced.
        cancellation_note = f"Cancellation reason: {reason}"
        appointment.notes = (
            f"{appointment.notes}\n{cancellation_note}"
            if appointment.notes
            else cancellation_note
        )
        update_fields.append("notes")
    appointment.save(update_fields=update_fields)

    log_activity(
        actor,
        action,
        _ENTITY_TYPE,
        entity_id=appointment.pk,
        application=appointment.application,
        details={
            "appointment_id": appointment.pk,
            "application_id": appointment.application_id,
            "from": from_status,
            "to": to_status,
            "slot_id": slot.pk,
            "slot_date": slot.date.isoformat(),
            "slot_booked_count": slot.booked_count,
            "actor": getattr(actor, "pk", None),
            "actor_role": get_role_code(actor),
            "reason": reason,
        },
    )
    return appointment


@transaction.atomic
def cancel(
    appointment: OfficeAppointment,
    actor,
    *,
    reason: str = "",
) -> OfficeAppointment:
    """Cancel a ``BOOKED`` appointment and release its reserved slot capacity.

    Only a ``BOOKED`` appointment may be cancelled; a terminal appointment (a
    repeat cancellation included) is rejected before capacity is touched, so the
    slot is released exactly once. The applicant-ownership / office-role check is
    re-applied against the freshly locked row.
    """
    slot, appointment = _lock_rows(appointment)
    from_status = _require_booked(appointment, S.CANCELLED)
    _ensure_can_cancel(appointment, actor)
    return _apply(
        appointment,
        slot,
        S.CANCELLED,
        actor,
        action=_ACTION_CANCELLED,
        from_status=from_status,
        reason=reason,
        release_capacity=True,
    )


@transaction.atomic
def complete(appointment: OfficeAppointment, actor) -> OfficeAppointment:
    """Mark a ``BOOKED`` appointment ``COMPLETED`` (office staff only).

    Capacity is deliberately *not* released: the appointment consumed its
    reserved slot. A repeated completion (or any terminal state) is rejected.
    """
    slot, appointment = _lock_rows(appointment)
    from_status = _require_booked(appointment, S.COMPLETED)
    _ensure_lifecycle_staff(actor)
    return _apply(
        appointment,
        slot,
        S.COMPLETED,
        actor,
        action=_ACTION_COMPLETED,
        from_status=from_status,
    )


@transaction.atomic
def no_show(appointment: OfficeAppointment, actor) -> OfficeAppointment:
    """Mark a ``BOOKED`` appointment ``NO_SHOW`` (office staff only).

    Capacity is deliberately *not* released; a repeated no-show (or any terminal
    state) is rejected.
    """
    slot, appointment = _lock_rows(appointment)
    from_status = _require_booked(appointment, S.NO_SHOW)
    _ensure_lifecycle_staff(actor)
    return _apply(
        appointment,
        slot,
        S.NO_SHOW,
        actor,
        action=_ACTION_NO_SHOW,
        from_status=from_status,
    )


# --- rescheduling (Stage 4) ---------------------------------------------------


def _lock_slot(slot_id: int) -> AppointmentSlot:
    """Lock one ``AppointmentSlot`` row (``FOR UPDATE``), with its schedule."""
    return (
        AppointmentSlot.objects.select_for_update()
        .select_related("schedule")
        .get(pk=slot_id)
    )


def _validate_target_slot(slot: AppointmentSlot, schedule) -> None:
    """Reject a target slot that is not active, effective or in the future.

    Mirrors the booking-time validation so a slot that could not be *booked* also
    cannot be *rescheduled into*. Office time is ``Africa/Addis_Ababa``.
    """
    if not schedule.is_active:
        raise InvalidAppointmentTransitionError(
            "The schedule for this slot is not active."
        )
    if schedule.effective_from > slot.date:
        raise InvalidAppointmentTransitionError(
            "This slot is outside the schedule's effective period."
        )
    if schedule.effective_to is not None and schedule.effective_to < slot.date:
        raise InvalidAppointmentTransitionError(
            "This slot is outside the schedule's effective period."
        )
    slot_start = timezone.make_aware(datetime.combine(slot.date, slot.start_time))
    if slot_start <= timezone.now():
        raise InvalidAppointmentTransitionError(
            "This slot is in the past and can no longer be booked."
        )


@transaction.atomic
def reschedule(
    appointment: OfficeAppointment,
    target_slot_id: int,
    actor,
    *,
    reason: str = "",
) -> OfficeAppointment:
    """Move a ``BOOKED`` appointment to a different slot, transferring capacity.

    Only a ``BOOKED`` appointment may move; a terminal appointment is rejected
    before any capacity changes, and the applicant-ownership / office-role check
    is re-applied against the freshly locked row.

    Lock order is **AppointmentSlot(s) -> OfficeAppointment**: the current slot
    id is read *without* a lock, the current and target slot ids are sorted and
    locked in ascending primary-key order (so request order can never invert the
    acquisition and deadlock two opposing reschedules), then the appointment is
    locked and re-checked. ``Application`` is not locked: rescheduling never
    touches the application workflow.

    If the old and target slots are the same, this is a safe no-op: no counts
    move and no audit row is written. Otherwise the old slot is decremented and
    the target slot incremented exactly once, the appointment's slot reference is
    updated and one ``appointment.rescheduled`` audit row is written — all in one
    transaction. If anything fails, both slot counts and the slot reference roll
    back together.
    """
    old_slot_id = appointment.slot_id  # unlocked read of the current slot id
    slot_ids = sorted({old_slot_id, target_slot_id})

    try:
        locked = {slot_id: _lock_slot(slot_id) for slot_id in slot_ids}
    except AppointmentSlot.DoesNotExist as exc:
        raise InvalidAppointmentTransitionError(
            "The target slot does not exist."
        ) from exc

    appointment = OfficeAppointment.objects.select_for_update().get(pk=appointment.pk)
    from_status = _require_booked(appointment, S.BOOKED)
    _ensure_can_reschedule(appointment, actor)

    # A concurrent move would leave the "old" slot stale: never adjust capacity
    # for a slot we did not lock.
    if appointment.slot_id != old_slot_id:
        raise InvalidAppointmentTransitionError(
            "This appointment was rescheduled concurrently; please retry."
        )

    if target_slot_id == old_slot_id:
        # Same-slot request: nothing to transfer and nothing to audit.
        return appointment

    old_slot = locked[old_slot_id]
    target_slot = locked[target_slot_id]
    _validate_target_slot(target_slot, target_slot.schedule)
    if target_slot.booked_count >= target_slot.capacity:
        raise InvalidAppointmentTransitionError(
            "This appointment slot is fully booked."
        )

    # Release the old slot exactly once, floored at zero so the model's
    # 0 <= booked_count <= capacity check always holds.
    old_slot.booked_count = max(old_slot.booked_count - 1, 0)
    old_slot.save(update_fields=["booked_count", "updated_at"])

    # Consume the target slot exactly once, through the database to stay correct
    # under any concurrency the row lock does not cover.
    AppointmentSlot.objects.filter(pk=target_slot.pk).update(
        booked_count=F("booked_count") + 1
    )
    target_slot.booked_count += 1

    appointment.slot = target_slot
    update_fields = ["slot", "updated_at"]
    reason = (reason or "").strip()
    if reason:
        # The reason is stored in the existing free-text notes field; no new
        # database column is introduced.
        reschedule_note = f"Reschedule reason: {reason}"
        appointment.notes = (
            f"{appointment.notes}\n{reschedule_note}"
            if appointment.notes
            else reschedule_note
        )
        update_fields.append("notes")
    appointment.save(update_fields=update_fields)

    log_activity(
        actor,
        _ACTION_RESCHEDULED,
        _ENTITY_TYPE,
        entity_id=appointment.pk,
        application=appointment.application,
        details={
            "appointment_id": appointment.pk,
            "application_id": appointment.application_id,
            "from": from_status,
            "to": appointment.status,
            "old_slot_id": old_slot.pk,
            "old_slot_date": old_slot.date.isoformat(),
            "old_slot_booked_count": old_slot.booked_count,
            "new_slot_id": target_slot.pk,
            "new_slot_date": target_slot.date.isoformat(),
            "new_slot_booked_count": target_slot.booked_count,
            "actor": getattr(actor, "pk", None),
            "actor_role": get_role_code(actor),
            "reason": reason,
        },
    )
    return appointment


# --- schedule configuration (Stage 5) ----------------------------------------

_SCHEDULE_ENTITY_TYPE = "AppointmentSchedule"

_ACTION_SCHEDULE_CREATED = "appointment.schedule.created"
_ACTION_SCHEDULE_UPDATED = "appointment.schedule.updated"
_ACTION_SCHEDULE_ACTIVATED = "appointment.schedule.activated"
_ACTION_SCHEDULE_DEACTIVATED = "appointment.schedule.deactivated"
_ACTION_SCHEDULE_SLOTS_GENERATED = "appointment.schedule.slots_generated"

# Bounded slot-generation window, in days from the window start. Future slots
# are replenished by re-saving the schedule (each create/update regenerates the
# window) or by a later scheduled job; a single call never writes an unbounded
# date range.
SLOT_GENERATION_WINDOW_DAYS = 60


class InvalidScheduleConfigurationError(Exception):
    """A schedule create/update is malformed or conflicts with existing data."""


def _schedule_snapshot(schedule: AppointmentSchedule) -> dict:
    """A JSON-safe view of a schedule used for change auditing."""
    return {
        "name": schedule.name,
        "office_location": schedule.office_location,
        "working_days": list(schedule.working_days or []),
        "start_time": schedule.start_time.isoformat(),
        "end_time": schedule.end_time.isoformat(),
        "slot_duration_minutes": schedule.slot_duration_minutes,
        "default_capacity": schedule.default_capacity,
        "effective_from": schedule.effective_from.isoformat(),
        "effective_to": (
            schedule.effective_to.isoformat() if schedule.effective_to else None
        ),
        "is_active": schedule.is_active,
    }


def _audit_schedule(actor, action: str, schedule: AppointmentSchedule, details: dict) -> None:
    """Write one schedule-level audit row (schedule_id + actor identity)."""
    log_activity(
        actor,
        action,
        _SCHEDULE_ENTITY_TYPE,
        entity_id=schedule.pk,
        details={
            "schedule_id": schedule.pk,
            **details,
            "actor": getattr(actor, "pk", None),
            "actor_role": get_role_code(actor),
        },
    )


def _audit_slot_generation(actor, schedule: AppointmentSchedule, summary: dict) -> None:
    """Audit a slot-generation run, but only when it actually created slots."""
    if summary["created"] <= 0:
        return
    log_activity(
        actor,
        _ACTION_SCHEDULE_SLOTS_GENERATED,
        _SCHEDULE_ENTITY_TYPE,
        entity_id=schedule.pk,
        details={
            "schedule_id": schedule.pk,
            "window_start": summary["window_start"],
            "window_end": summary["window_end"],
            "created": summary["created"],
            "skipped": summary["skipped"],
            "actor": getattr(actor, "pk", None),
            "actor_role": get_role_code(actor),
        },
    )


def _validate_effective_dates(attrs: dict) -> None:
    """Reject an effective range whose end precedes its start."""
    effective_to = attrs.get("effective_to")
    if effective_to is not None and effective_to < attrs["effective_from"]:
        raise InvalidScheduleConfigurationError(
            "The effective end date cannot precede the effective start date."
        )


def _ranges_overlap(a_from: date, a_to: date | None, b_from: date, b_to: date | None) -> bool:
    """True when two effective date ranges intersect (open ends included)."""
    a_to = a_to or date.max
    b_to = b_to or date.max
    return a_from <= b_to and b_from <= a_to


def _assert_no_conflicting_active_schedule(attrs: dict, *, exclude_pk=None) -> None:
    """Reject a new/updated *active* schedule overlapping another active one.

    Only active schedules conflict: an inactive schedule never accepts bookings,
    so it may freely overlap. The check is advisory of ``is_active`` (a missing
    value means the model default, active).
    """
    if not attrs.get("is_active", True):
        return
    query = AppointmentSchedule.objects.filter(is_active=True)
    if exclude_pk is not None:
        query = query.exclude(pk=exclude_pk)
    for other in query:
        if _ranges_overlap(
            attrs["effective_from"],
            attrs.get("effective_to"),
            other.effective_from,
            other.effective_to,
        ):
            raise InvalidScheduleConfigurationError(
                "Another active schedule already covers an overlapping effective "
                f"period ('{other.name}')."
            )


def _assert_update_preserves_booked_slots(schedule: AppointmentSchedule, attrs: dict) -> None:
    """Reject an update that would strand a future slot that already has bookings.

    A booked slot is only stranded by a change that *newly* excludes it — one
    that satisfied the schedule's working days and office hours before the
    update but no longer does afterwards. An unchanged field therefore never
    rejects a change, and a slot that was already outside the schedule's nominal
    hours is left alone. Past and unbooked slots are never considered: historical
    slots are never touched and empty slots stay valid.
    """
    today = timezone.localdate()
    old_days = set(schedule.working_days or [])
    new_days = set(attrs.get("working_days", schedule.working_days) or [])
    old_start, old_end = schedule.start_time, schedule.end_time
    new_start = attrs.get("start_time", schedule.start_time)
    new_end = attrs.get("end_time", schedule.end_time)
    for slot in schedule.slots.filter(booked_count__gt=0, date__gte=today):
        was_valid = (
            slot.date.weekday() in old_days
            and slot.start_time >= old_start
            and slot.end_time <= old_end
        )
        still_valid = (
            slot.date.weekday() in new_days
            and slot.start_time >= new_start
            and slot.end_time <= new_end
        )
        if was_valid and not still_valid:
            raise InvalidScheduleConfigurationError(
                f"Slot on {slot.date} {slot.start_time} has {slot.booked_count} "
                "booking(s) and would fall outside the schedule's working days or "
                "office hours after this change."
            )


def _slot_windows(schedule: AppointmentSchedule) -> list[tuple[time, time]]:
    """The ``(start, end)`` windows produced by one day of a schedule.

    Stepped by ``slot_duration_minutes`` from ``start_time``; a partial final
    window is dropped so every generated slot is a full appointment length.
    """
    step = timedelta(minutes=schedule.slot_duration_minutes)
    cursor = datetime.combine(date.min, schedule.start_time)
    close = datetime.combine(date.min, schedule.end_time)
    windows: list[tuple[time, time]] = []
    while cursor + step <= close:
        windows.append((cursor.time(), (cursor + step).time()))
        cursor += step
    return windows


@transaction.atomic
def generate_slots(
    schedule: AppointmentSchedule,
    actor=None,
    *,
    window_days: int = SLOT_GENERATION_WINDOW_DAYS,
) -> dict:
    """Idempotently generate bookable slots for a bounded future window.

    The window runs from ``max(effective_from, today)`` for ``window_days``
    (capped by ``effective_to``), so a single call never writes an unbounded
    range and past slots are never produced. Each working day yields the
    schedule's slot windows; a slot that already exists is left untouched —
    ``booked_count`` and ``capacity`` are never overwritten — so repeated calls
    (and concurrent calls, serialised by the lock below) create no duplicates.

    The schedule row is locked (``FOR UPDATE``) so two generations of the same
    schedule run one after another rather than racing on the unique
    ``(schedule, date, start_time)`` key. Returns a summary dict
    ``{"created", "skipped", "window_start", "window_end"}``.
    """
    schedule = AppointmentSchedule.objects.select_for_update().get(pk=schedule.pk)
    if not schedule.is_active:
        return {"created": 0, "skipped": 0, "window_start": None, "window_end": None}

    now = timezone.now()
    today = timezone.localdate()
    window_start = max(schedule.effective_from, today)
    window_end = window_start + timedelta(days=window_days - 1)
    if schedule.effective_to is not None and schedule.effective_to < window_end:
        window_end = schedule.effective_to

    windows = _slot_windows(schedule)
    working_days = set(schedule.working_days or [])
    created = 0
    skipped = 0

    if windows and window_end >= window_start:
        current = window_start
        while current <= window_end:
            if current.weekday() in working_days:
                for start, end in windows:
                    if timezone.make_aware(datetime.combine(current, start)) <= now:
                        # Never generate past slots (covers today's elapsed ones).
                        continue
                    _, was_created = AppointmentSlot.objects.get_or_create(
                        schedule=schedule,
                        date=current,
                        start_time=start,
                        defaults={
                            "end_time": end,
                            "capacity": schedule.default_capacity,
                        },
                    )
                    if was_created:
                        created += 1
                    else:
                        skipped += 1
            current += timedelta(days=1)

    return {
        "created": created,
        "skipped": skipped,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
    }


@transaction.atomic
def create_schedule(actor, attrs: dict) -> AppointmentSchedule:
    """Create a schedule, generate its slots and audit — atomically.

    Conflicts with another active schedule are rejected before anything is
    written. ``created_by`` is server-derived from the authenticated actor;
    clients cannot supply it.
    """
    data = dict(attrs)
    data.setdefault("is_active", True)
    _validate_effective_dates(data)
    _assert_no_conflicting_active_schedule(data)

    schedule = AppointmentSchedule.objects.create(created_by=actor, **data)
    _audit_schedule(
        actor, _ACTION_SCHEDULE_CREATED, schedule, {"changes": _schedule_snapshot(schedule)}
    )
    summary = generate_slots(schedule, actor)
    _audit_slot_generation(actor, schedule, summary)
    return schedule


@transaction.atomic
def update_schedule(schedule: AppointmentSchedule, actor, attrs: dict) -> AppointmentSchedule:
    """Update a schedule, regenerate its slots and audit — atomically.

    Only the supplied fields change. The change is rejected if it would overlap
    another active schedule or exclude a future slot that already has bookings.
    Existing slots are never modified, so capacity and ``booked_count`` for
    already-generated slots are preserved.
    """
    schedule = AppointmentSchedule.objects.select_for_update().get(pk=schedule.pk)
    merged = {
        "name": attrs.get("name", schedule.name),
        "office_location": attrs.get("office_location", schedule.office_location),
        "working_days": attrs.get("working_days", schedule.working_days),
        "start_time": attrs.get("start_time", schedule.start_time),
        "end_time": attrs.get("end_time", schedule.end_time),
        "slot_duration_minutes": attrs.get(
            "slot_duration_minutes", schedule.slot_duration_minutes
        ),
        "default_capacity": attrs.get("default_capacity", schedule.default_capacity),
        "effective_from": attrs.get("effective_from", schedule.effective_from),
        "effective_to": attrs.get("effective_to", schedule.effective_to),
        "is_active": attrs.get("is_active", schedule.is_active),
    }
    _validate_effective_dates(merged)
    _assert_no_conflicting_active_schedule(merged, exclude_pk=schedule.pk)
    _assert_update_preserves_booked_slots(schedule, merged)

    before = _schedule_snapshot(schedule)
    for field, value in merged.items():
        setattr(schedule, field, value)
    schedule.save()
    after = _schedule_snapshot(schedule)
    changes = {
        key: {"from": before[key], "to": after[key]}
        for key in after
        if before.get(key) != after[key]
    }

    if "is_active" in changes:
        action = (
            _ACTION_SCHEDULE_ACTIVATED
            if schedule.is_active
            else _ACTION_SCHEDULE_DEACTIVATED
        )
    else:
        action = _ACTION_SCHEDULE_UPDATED
    _audit_schedule(actor, action, schedule, {"changes": changes})

    summary = generate_slots(schedule, actor)
    _audit_slot_generation(actor, schedule, summary)
    return schedule

