"""Appointment admin governance (Stage 6).

Schedules, slots and appointments are created, updated, booked and advanced
exclusively through the audited API + workflow service
(:mod:`apps.appointments.workflow`), which enforce the role/ownership rules, the
slot-capacity invariants (``0 <= booked_count <= capacity``), the single-active
appointment rule and the append-only audit trail. To keep the admin from
becoming an unaudited side door around those decisions, every appointment model
is exposed for inspection only: all fields are read-only, the slot inline cannot
add or remove rows, and create/change/delete are denied. Listing, filtering,
searching and viewing remain available.

Access is limited to staff who *also* hold the ``MANAGER`` or ``ADMINISTRATOR``
role (matching the API's ``APPOINTMENT_SCHEDULE_ROLES``), not merely ``is_staff``.

The single mutation offered here is deactivating a schedule. It is safe and
audited because it requires an explicit POST confirmation and delegates to
:func:`apps.appointments.workflow.update_schedule`, so the state change and its
``appointment.schedule.deactivated`` audit row are written exactly as the API
path would write them.
"""

from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.shortcuts import render

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode

from . import workflow
from .models import AppointmentSchedule, AppointmentSlot, OfficeAppointment

# Roles allowed to reach the appointment admin at all (staff AND one of these).
_ADMIN_ROLES = frozenset({RoleCode.MANAGER, RoleCode.ADMINISTRATOR})

# Every field is inspection-only; nothing is editable here.
_SCHEDULE_FIELDS = (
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
    "created_by",
    "created_at",
    "updated_at",
)

_SLOT_FIELDS = (
    "schedule",
    "date",
    "start_time",
    "end_time",
    "capacity",
    "booked_count",
    "created_at",
    "updated_at",
)

_APPOINTMENT_FIELDS = (
    "slot",
    "application",
    "booked_by",
    "purpose",
    "status",
    "notes",
    "created_at",
    "updated_at",
)

_DEACTIVATE_TEMPLATE = (
    "admin/appointments/appointmentschedule/deactivate_confirmation.html"
)


def _is_appointment_admin(user) -> bool:
    """True only for active staff whose role is MANAGER or ADMINISTRATOR.

    Role is checked in addition to ``is_staff`` so that a staff flag alone never
    grants access to appointment records.
    """
    if not (user and user.is_active and user.is_staff):
        return False
    return get_role_code(user) in _ADMIN_ROLES


class AppointmentSlotInline(admin.TabularInline):
    """Slots shown on the schedule page for inspection only."""

    model = AppointmentSlot
    extra = 0
    can_delete = False
    readonly_fields = _SLOT_FIELDS
    fields = _SLOT_FIELDS

    def has_add_permission(self, request, obj=None):
        # Slots are produced by the workflow's bounded, idempotent generator.
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AppointmentSchedule)
class AppointmentScheduleAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "office_location",
        "start_time",
        "end_time",
        "is_active",
        "effective_from",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "office_location")
    inlines = [AppointmentSlotInline]
    readonly_fields = _SCHEDULE_FIELDS
    actions = ["deactivate_schedules"]

    # --- access gate (staff AND MANAGER/ADMINISTRATOR) ------------------------

    def has_module_permission(self, request):
        return _is_appointment_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_appointment_admin(request.user)

    def has_add_permission(self, request):
        # Schedules are created through the audited API, never here.
        return False

    def has_change_permission(self, request, obj=None):
        # List-level change permission is granted so the audited action below is
        # available; object-level editing is denied, so the change page renders
        # read-only (Django allows viewing without change).
        return obj is None and _is_appointment_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        # Deleting a schedule would cascade-delete historical slots/bookings.
        return False

    # --- workflow-backed deactivation (audited) -------------------------------

    @admin.action(
        description="Deactivate selected schedules (workflow-audited)",
        permissions=["change"],
    )
    def deactivate_schedules(self, request, queryset):
        """Deactivate schedules through the audited workflow, after confirmation.

        The first POST renders a confirmation page; the confirmed POST re-enters
        this method with ``post=yes`` and delegates each row to
        :func:`apps.appointments.workflow.update_schedule`, which re-validates
        under a row lock and writes the ``appointment.schedule.deactivated``
        audit entry. Already-inactive rows are skipped; a rejected row is
        reported and left unchanged.
        """
        if request.POST.get("post"):
            deactivated = 0
            for schedule in queryset.order_by("pk"):
                if not schedule.is_active:
                    continue
                try:
                    workflow.update_schedule(
                        schedule, request.user, {"is_active": False}
                    )
                except workflow.InvalidScheduleConfigurationError as exc:
                    self.message_user(
                        request,
                        f"'{schedule.name}' was not deactivated: {exc}",
                        level=messages.ERROR,
                    )
                    continue
                deactivated += 1
            if deactivated:
                self.message_user(
                    request,
                    f"Deactivated {deactivated} schedule(s).",
                    level=messages.SUCCESS,
                )
            return None

        context = {
            **self.admin_site.each_context(request),
            "title": "Deactivate schedules",
            "queryset": queryset,
            "opts": self.model._meta,
            "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
        }
        return render(request, _DEACTIVATE_TEMPLATE, context)


@admin.register(AppointmentSlot)
class AppointmentSlotAdmin(admin.ModelAdmin):
    list_display = ("schedule", "date", "start_time", "end_time", "capacity", "booked_count")
    list_filter = ("date", "schedule")
    search_fields = ("schedule__name",)
    readonly_fields = _SLOT_FIELDS

    def has_module_permission(self, request):
        return _is_appointment_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_appointment_admin(request.user)

    def has_add_permission(self, request):
        # Slots come from the workflow's bounded, idempotent generator.
        return False

    def has_change_permission(self, request, obj=None):
        # ``capacity``/``booked_count`` are workflow-owned; inspection only.
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OfficeAppointment)
class OfficeAppointmentAdmin(admin.ModelAdmin):
    list_display = ("application", "slot", "status", "booked_by", "created_at")
    list_filter = ("status",)
    search_fields = ("application__reference_number",)
    readonly_fields = _APPOINTMENT_FIELDS

    def has_module_permission(self, request):
        return _is_appointment_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_appointment_admin(request.user)

    def has_add_permission(self, request):
        # Bookings are created through the audited atomic booking API.
        return False

    def has_change_permission(self, request, obj=None):
        # ``status`` changes go through the workflow's lifecycle/reschedule
        # services so capacity is never adjusted outside a transaction.
        return False

    def has_delete_permission(self, request, obj=None):
        # History is append-only; an appointment is cancelled, never deleted.
        return False
