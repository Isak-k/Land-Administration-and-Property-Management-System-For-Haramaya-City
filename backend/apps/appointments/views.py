"""Appointment management API — read surface (Stage 1), booking (Stage 2),
lifecycle transitions (Stage 3), atomic rescheduling (Stage 4) and schedule
configuration (Stage 5).

Stage 1 exposes the active office schedule, bookable slots and office/applicant
bookings. Stage 2 adds atomic booking creation (``POST /api/appointments/``).
Stage 3 adds the cancellation / completion / no-show actions
(``POST /api/appointments/{id}/{cancel,complete,no-show}/``). Stage 4 adds
rescheduling (``PATCH /api/appointments/{id}/``). Stage 5 adds schedule
configuration (``POST /api/appointments/schedule/`` and
``PATCH /api/appointments/schedule/{id}/``), preserving the Stage 1 read of the
active schedule; every state/capacity/schedule change is delegated to
:mod:`apps.appointments.workflow`, so the views never touch ``status``, the slot
reference, slot capacity or schedule fields directly.

Visibility is role-scoped in :meth:`AppointmentViewSet.get_queryset` and gated
by :class:`apps.appointments.permissions.AppointmentPermission`; applicants can
only ever reach appointments tied to applications they own. Office time is
computed in the configured ``Africa/Addis_Ababa`` timezone.
"""

from __future__ import annotations

from datetime import date, datetime

from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.utils import timezone
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.models import Application
from apps.applications.permissions import APPLICANT_OWNER_ROLES, owns_application
from apps.appointments import workflow as appointment_workflow
from apps.appointments.models import (
    AppointmentSchedule,
    AppointmentSlot,
    OfficeAppointment,
    OfficeAppointmentStatus,
)
from apps.appointments.permissions import (
    APPOINTMENT_READ_ALL_ROLES,
    AppointmentPermission,
    is_bookable_application,
)
from apps.appointments.serializers import (
    ApplicantOfficeAppointmentSerializer,
    AppointmentScheduleSerializer,
    AppointmentScheduleWriteSerializer,
    AppointmentSlotSerializer,
    OfficeAppointmentCreateSerializer,
    OfficeAppointmentRescheduleSerializer,
    OfficeAppointmentSerializer,
)
from apps.audit.services import log_activity


class AppointmentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Appointments: role-scoped reads plus the schedule and slot lookups."""

    permission_classes = [IsAuthenticated, AppointmentPermission]
    serializer_class = OfficeAppointmentSerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ["created_at", "status"]
    ordering = ["-created_at"]
    # Only numeric ids reach the detail route, so a malformed id is a URL miss
    # (404) rather than a server error.
    lookup_value_regex = r"\d+"
    # The detail route accepts PATCH (reschedule) but never PUT: a full update
    # would imply client-settable fields the API deliberately owns.
    http_method_names = ["get", "post", "patch", "head", "options"]

    # --- queryset & serialization ---------------------------------------------

    def get_queryset(self):
        queryset = OfficeAppointment.objects.select_related(
            "slot",
            "slot__schedule",
            "application",
            "booked_by",
        )

        code = get_role_code(self.request.user)
        if code in APPOINTMENT_READ_ALL_ROLES:
            scoped = queryset
        elif code == RoleCode.APPLICANT:
            # Ownership is derived server-side; list/retrieve then filters the
            # scoped set, so another applicant's booking resolves to 404.
            scoped = self._restrict_to_owned(queryset, self.request.user)
        else:
            scoped = queryset.none()

        return self._apply_filters(scoped)

    def _apply_filters(self, queryset):
        params = self.request.query_params
        status_filter = params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        application = params.get("application")
        if application:
            queryset = queryset.filter(application_id=application)
        date_filter = params.get("date")
        if date_filter:
            queryset = queryset.filter(slot__date=date_filter)
        booked_by = params.get("booked_by")
        if booked_by:
            queryset = queryset.filter(booked_by_id=booked_by)
        return queryset

    @staticmethod
    def _restrict_to_owned(queryset, user):
        """Limit ``queryset`` to applications ``user`` owns as an applicant."""
        person_id = getattr(user, "person_id", None)
        if person_id is None:
            return queryset.none()
        return queryset.filter(
            application__participants__person_id=person_id,
            application__participants__participant_role__in=APPLICANT_OWNER_ROLES,
        ).distinct()

    def get_serializer_class(self):
        if get_role_code(self.request.user) == RoleCode.APPLICANT:
            return ApplicantOfficeAppointmentSerializer
        return OfficeAppointmentSerializer

    # --- booking creation (Stage 2) -------------------------------------------

    def create(self, request, *args, **kwargs):
        """Atomically book an eligible application into a bookable slot.

        Accepts only ``slot``, ``application``, ``purpose`` and ``notes``; the
        booking identity, status and slot capacity are derived here and can
        never be set by the client.

        Lock order is **AppointmentSlot -> Application**. No existing code path
        acquires these two rows in the opposite order (``Application`` is only
        ever the innermost lock: the workflow locks ``Application`` alone and
        the survey module locks ``SurveyTask`` before ``Application``), so this
        introduces no reverse acquisition and cannot deadlock with them.

        Everything — the booking row, the slot capacity increment and the audit
        entry — happens inside one transaction: any validation failure or audit
        error rolls all of it back.
        """
        serializer = OfficeAppointmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slot_id = serializer.validated_data["slot"].pk
        application_id = serializer.validated_data["application"].pk
        purpose = serializer.validated_data["purpose"]
        notes = serializer.validated_data.get("notes", "")

        actor = request.user
        code = get_role_code(actor)

        with transaction.atomic():
            # 1. Lock the requested slot (serialises competing bookings for it).
            slot = (
                AppointmentSlot.objects.select_for_update()
                .select_related("schedule")
                .get(pk=slot_id)
            )
            schedule = slot.schedule

            # 2-3. The slot must belong to an active, effective, future window.
            self._validate_slot(slot, schedule)

            # 4. Capacity, read under the slot lock.
            if slot.booked_count >= slot.capacity:
                raise ValidationError(
                    {"slot": ["This appointment slot is fully booked."]}
                )

            # 5. Lock the application row: competing bookings for the *same*
            # application (even on different slots) are serialised from here.
            application = Application.objects.select_for_update().get(
                pk=application_id
            )

            # 6. Re-check ownership/eligibility against the locked row, never
            # the client's claim.
            if code == RoleCode.APPLICANT and not owns_application(actor, application):
                raise PermissionDenied(
                    "You may only book appointments for your own applications."
                )
            if not is_bookable_application(application):
                raise ValidationError(
                    {
                        "application": [
                            "This application is not eligible for an appointment. "
                            "Only submitted, non-terminal applications can be booked."
                        ]
                    }
                )

            # 7. One active BOOKED appointment per application.
            if OfficeAppointment.objects.filter(
                application=application,
                status=OfficeAppointmentStatus.BOOKED,
            ).exists():
                raise ValidationError(
                    {"application": ["This application already has an active appointment."]}
                )

            # 8. Create with the server-derived identity and status.
            appointment = OfficeAppointment.objects.create(
                slot=slot,
                application=application,
                booked_by=actor,
                purpose=purpose,
                status=OfficeAppointmentStatus.BOOKED,
                notes=notes,
            )

            # 9. Increment capacity through the database to stay correct under
            # any concurrency the lock does not cover.
            AppointmentSlot.objects.filter(pk=slot.pk).update(
                booked_count=F("booked_count") + 1
            )
            slot.booked_count += 1  # keep the in-memory row consistent

            # 10. Audit in the same transaction as the booking + increment.
            log_activity(
                actor,
                "appointment.booked",
                "OfficeAppointment",
                entity_id=appointment.pk,
                application=application,
                details={
                    "slot_id": slot.pk,
                    "slot_date": slot.date.isoformat(),
                    "slot_start_time": slot.start_time.isoformat(),
                    "slot_end_time": slot.end_time.isoformat(),
                    "schedule_id": schedule.pk,
                    "booked_by": actor.pk,
                    "booked_by_role": code,
                    "status": OfficeAppointmentStatus.BOOKED,
                },
            )

        response_serializer = (
            ApplicantOfficeAppointmentSerializer
            if code == RoleCode.APPLICANT
            else OfficeAppointmentSerializer
        )
        return Response(
            response_serializer(appointment).data,
            status=status.HTTP_201_CREATED,
        )

    @staticmethod
    def _validate_slot(slot, schedule):
        """Reject a slot that is not active, effective or in the future.

        Office hours and dates are evaluated in the configured
        ``Africa/Addis_Ababa`` timezone.
        """
        if not schedule.is_active:
            raise ValidationError(
                {"slot": ["The schedule for this slot is not active."]}
            )
        if schedule.effective_from > slot.date:
            raise ValidationError(
                {"slot": ["This slot is outside the schedule's effective period."]}
            )
        if schedule.effective_to is not None and schedule.effective_to < slot.date:
            raise ValidationError(
                {"slot": ["This slot is outside the schedule's effective period."]}
            )

        slot_start = timezone.make_aware(datetime.combine(slot.date, slot.start_time))
        if slot_start <= timezone.now():
            raise ValidationError(
                {"slot": ["This slot is in the past and can no longer be booked."]}
            )

    # --- lifecycle transitions (Stage 3) --------------------------------------

    def _run_lifecycle_transition(self, request, transition, **kwargs):
        """Resolve, then drive one lifecycle move through the workflow service.

        The appointment is resolved through the role-scoped queryset, so an
        applicant can only ever reach their own bookings: another applicant's id
        is a 404 (matching the read endpoints) rather than a leak of existence.
        All state rules and the lock order live in the workflow; the view only
        maps its typed errors to DRF responses.
        """
        appointment = get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])
        try:
            appointment = transition(appointment, request.user, **kwargs)
        except appointment_workflow.InvalidAppointmentTransitionError as exc:
            raise ValidationError({"status": [str(exc)]}) from exc
        except appointment_workflow.AppointmentTransitionForbiddenError as exc:
            raise PermissionDenied(str(exc)) from exc

        serializer_class = (
            ApplicantOfficeAppointmentSerializer
            if get_role_code(request.user) == RoleCode.APPLICANT
            else OfficeAppointmentSerializer
        )
        return Response(serializer_class(appointment).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel a ``BOOKED`` appointment (its applicant, or office staff)."""
        reason = str(request.data.get("reason") or "")
        return self._run_lifecycle_transition(
            request, appointment_workflow.cancel, reason=reason
        )

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Mark a ``BOOKED`` appointment ``COMPLETED`` (office staff only)."""
        return self._run_lifecycle_transition(request, appointment_workflow.complete)

    @action(detail=True, methods=["post"], url_path="no-show")
    def no_show(self, request, pk=None):
        """Mark a ``BOOKED`` appointment ``NO_SHOW`` (office staff only)."""
        return self._run_lifecycle_transition(request, appointment_workflow.no_show)

    # --- rescheduling (Stage 4) -----------------------------------------------

    def partial_update(self, request, *args, **kwargs):
        """Reschedule a ``BOOKED`` appointment to a new slot (``PATCH``).

        Accepts only ``slot`` (and an optional ``reason``); the request can never
        set ``application``, ``booked_by``, ``status``, the slot's
        ``booked_count``, audit fields or timestamps. The appointment is resolved
        through the role-scoped queryset, so another applicant's booking is a 404
        (matching the read endpoints). All state and capacity rules — including
        the lock order and the atomic capacity transfer — live in the workflow
        service; the view only maps its typed errors to DRF responses.
        """
        appointment = get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])
        serializer = OfficeAppointmentRescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            appointment = appointment_workflow.reschedule(
                appointment,
                serializer.validated_data["slot"].pk,
                request.user,
                reason=serializer.validated_data.get("reason", ""),
            )
        except appointment_workflow.InvalidAppointmentTransitionError as exc:
            raise ValidationError({"slot": [str(exc)]}) from exc
        except appointment_workflow.AppointmentTransitionForbiddenError as exc:
            raise PermissionDenied(str(exc)) from exc

        serializer_class = (
            ApplicantOfficeAppointmentSerializer
            if get_role_code(request.user) == RoleCode.APPLICANT
            else OfficeAppointmentSerializer
        )
        return Response(serializer_class(appointment).data)

    # --- schedule configuration (Stage 5) -------------------------------------

    @action(detail=False, methods=["get", "post"], url_path="schedule")
    def schedule(self, request):
        """Read the active schedule, or create a new one.

        ``GET`` preserves the Stage 1 behavior: the currently active and
        effective schedule (or explicit JSON ``null``). ``POST`` creates a
        schedule; only the client-controlled configuration fields are accepted
        and the assignment, slot generation and audit are all delegated to the
        workflow service.
        """
        if request.method == "POST":
            return self._create_schedule(request)
        return self._active_schedule(request)

    def _active_schedule(self, request):
        today = timezone.localdate()
        schedule = (
            AppointmentSchedule.objects.filter(
                is_active=True,
                effective_from__lte=today,
            )
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=today))
            .order_by("-effective_from", "-id")
            .first()
        )
        if schedule is None:
            # No active schedule: return an explicit JSON ``null`` (a DRF
            # ``Response(None)`` would render an empty body).
            return JsonResponse(None, safe=False)
        return Response(AppointmentScheduleSerializer(schedule).data)

    def _create_schedule(self, request):
        serializer = AppointmentScheduleWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            schedule = appointment_workflow.create_schedule(
                request.user, serializer.validated_data
            )
        except appointment_workflow.InvalidScheduleConfigurationError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(
            AppointmentScheduleSerializer(schedule).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["patch"], url_path=r"schedule/(?P<schedule_id>\d+)")
    def schedule_detail(self, request, schedule_id=None):
        """Update an existing schedule (``PATCH``), preserving existing bookings.

        A partial write: only the supplied configuration fields change. The
        workflow service re-validates under a row lock and rejects a change that
        would overlap another active schedule or strand a future booked slot.
        """
        schedule = get_object_or_404(AppointmentSchedule, pk=schedule_id)
        serializer = AppointmentScheduleWriteSerializer(
            schedule, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        try:
            schedule = appointment_workflow.update_schedule(
                schedule, request.user, serializer.validated_data
            )
        except appointment_workflow.InvalidScheduleConfigurationError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(AppointmentScheduleSerializer(schedule).data)

    # --- slots ----------------------------------------------------------------

    @action(detail=False, methods=["get"])
    def slots(self, request):
        """Return the bookable slots for ``?date=YYYY-MM-DD``.

        Excludes slots whose schedule is inactive or out of its effective date
        range, slots that are already fully booked and slots whose start time
        is in the past (in office time). The response is a plain list.
        """
        raw_date = request.query_params.get("date")
        if not raw_date:
            raise ValidationError(
                {"date": ["This query parameter is required (YYYY-MM-DD)."]}
            )
        try:
            target_date = date.fromisoformat(raw_date)
        except (TypeError, ValueError):
            raise ValidationError(
                {"date": ["Enter a valid date in YYYY-MM-DD format."]}
            )

        now = timezone.localtime()
        today = now.date()
        if target_date < today:
            # A wholly past date never has bookable slots.
            return Response([])

        queryset = (
            AppointmentSlot.objects.select_related("schedule")
            .filter(
                date=target_date,
                schedule__is_active=True,
                schedule__effective_from__lte=target_date,
                booked_count__lt=F("capacity"),
            )
            .filter(
                Q(schedule__effective_to__isnull=True)
                | Q(schedule__effective_to__gte=target_date)
            )
            .order_by("start_time")
        )

        if target_date == today:
            # Same-day slots whose window has already opened are no longer
            # bookable; only strictly later starts remain.
            queryset = queryset.filter(start_time__gt=now.time())

        serializer = AppointmentSlotSerializer(queryset, many=True)
        return Response(serializer.data)

    # --- personal listing -----------------------------------------------------

    @action(detail=False, methods=["get"])
    def mine(self, request):
        """The applicant's own bookings (paginated, restricted shape)."""
        queryset = self.filter_queryset(self.get_queryset())
        serializer_class = ApplicantOfficeAppointmentSerializer
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                serializer_class(page, many=True).data
            )
        return Response(serializer_class(queryset, many=True).data)
