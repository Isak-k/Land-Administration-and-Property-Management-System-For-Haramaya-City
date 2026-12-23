"""Appointment admin governance tests (Stage 6).

The Django admin must not become an unaudited side door around the appointment
API and its workflow service. These tests pin the governance contract:

* schedules, slots and appointments are inspection-only (all fields read-only,
  add/change/delete denied);
* the slot inline cannot add or remove rows;
* access requires the ``MANAGER`` or ``ADMINISTRATOR`` role **and** ``is_staff``
  — a staff flag alone never grants access;
* the single mutation, deactivating a schedule, is offered as an admin action
  that renders a POST confirmation first and then delegates to
  :func:`apps.appointments.workflow.update_schedule`, so the state change and its
  ``appointment.schedule.deactivated`` audit row are written exactly as the API
  would write them.
"""

from datetime import time

import pytest
from django.contrib.admin.sites import AdminSite
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import RoleCode
from apps.appointments.admin import (
    AppointmentScheduleAdmin,
    AppointmentSlotAdmin,
    AppointmentSlotInline,
    OfficeAppointmentAdmin,
)
from apps.appointments.models import AppointmentSchedule, AppointmentSlot, OfficeAppointment
from apps.audit.models import ActivityLog
from tests.helpers import make_user_for_role

# The template rendered by the deactivation confirmation step.
_DEACTIVATE_TEMPLATE = (
    "admin/appointments/appointmentschedule/deactivate_confirmation.html"
)


def _request(*, user, method="get", data=None, path="/"):
    """A request carrying ``user``, as the admin permission checks need."""
    factory = RequestFactory()
    request = getattr(factory, method)(path, data or {})
    request.user = user
    return request


def _admin_client(user) -> Client:
    """A Django admin test client already logged in as ``user``."""
    client = Client()
    client.force_login(user)
    return client


def _changelist_url() -> str:
    return reverse("admin:appointments_appointmentschedule_changelist")


def _staff_user(code=RoleCode.MANAGER, *, email="appt.admin@example.com", is_staff=True):
    return make_user_for_role(code, email=email, is_staff=is_staff)


def _make_schedule(**kwargs) -> AppointmentSchedule:
    defaults = {
        "name": "Head office",
        "office_location": "Haramaya",
        "working_days": [0, 1, 2, 3, 4],
        "start_time": time(9, 0),
        "end_time": time(12, 0),
        "slot_duration_minutes": 30,
        "default_capacity": 2,
        "effective_from": timezone.localdate(),
        "is_active": True,
    }
    defaults.update(kwargs)
    return AppointmentSchedule.objects.create(**defaults)


# --- inspection-only restrictions --------------------------------------------


@pytest.mark.django_db
def test_schedule_admin_denies_add_delete_and_object_edit():
    admin = AppointmentScheduleAdmin(AppointmentSchedule, AdminSite())
    request = _request(user=_staff_user())
    schedule = _make_schedule()

    # Schedules are created through the audited API, never the admin.
    assert admin.has_add_permission(request) is False
    # Object-level change is denied (the change page renders read-only) …
    assert admin.has_change_permission(request, obj=schedule) is False
    # … list-level change is only what exposes the audited action below.
    assert admin.has_change_permission(request, obj=None) is True
    assert admin.has_delete_permission(request) is False
    assert admin.has_delete_permission(request, obj=None) is False


@pytest.mark.django_db
def test_schedule_admin_fields_are_inspectable():
    admin = AppointmentScheduleAdmin(AppointmentSchedule, AdminSite())
    request = _request(user=_staff_user())

    readonly = set(admin.get_readonly_fields(request))
    assert {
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
    } <= readonly
    # Listing/filtering/searching/viewing are preserved for staff inspection.
    assert admin.has_view_permission(request) is True
    assert admin.list_display
    assert admin.list_filter
    assert admin.search_fields


@pytest.mark.django_db
def test_slot_inline_is_inspection_only():
    inline = AppointmentSlotInline(AppointmentSchedule, AdminSite())
    request = _request(user=_staff_user())

    assert inline.has_add_permission(request) is False
    assert inline.has_change_permission(request) is False
    assert inline.can_delete is False
    assert {"schedule", "capacity", "booked_count"} <= set(
        inline.get_readonly_fields(request)
    )


@pytest.mark.django_db
def test_slot_admin_denies_add_change_delete():
    admin = AppointmentSlotAdmin(AppointmentSlot, AdminSite())
    request = _request(user=_staff_user())

    assert admin.has_add_permission(request) is False
    assert admin.has_change_permission(request) is False
    assert admin.has_change_permission(request, obj=None) is False
    assert admin.has_delete_permission(request) is False
    assert admin.has_view_permission(request) is True
    assert {"capacity", "booked_count"} <= set(admin.get_readonly_fields(request))


@pytest.mark.django_db
def test_appointment_admin_denies_add_change_delete():
    admin = OfficeAppointmentAdmin(OfficeAppointment, AdminSite())
    request = _request(user=_staff_user())

    assert admin.has_add_permission(request) is False
    assert admin.has_change_permission(request) is False
    assert admin.has_change_permission(request, obj=None) is False
    assert admin.has_delete_permission(request) is False
    assert admin.has_view_permission(request) is True
    assert {"status", "slot", "application"} <= set(
        admin.get_readonly_fields(request)
    )


# --- role gate ----------------------------------------------------------------


@pytest.mark.django_db
def test_admin_access_requires_manager_or_administrator_role():
    admin = AppointmentScheduleAdmin(AppointmentSchedule, AdminSite())

    # A staff user whose role is not MANAGER/ADMINISTRATOR is refused.
    applicant_staff = _staff_user(RoleCode.APPLICANT, email="applicant.staff@example.com")
    request = _request(user=applicant_staff)
    assert admin.has_module_permission(request) is False
    assert admin.has_view_permission(request) is False
    assert admin.has_change_permission(request, obj=None) is False

    # A MANAGER who is not staff is refused (staff flag is required too).
    non_staff_manager = _staff_user(
        RoleCode.MANAGER, email="manager.nonstaff@example.com", is_staff=False
    )
    assert admin.has_view_permission(_request(user=non_staff_manager)) is False

    # A staff MANAGER and a staff ADMINISTRATOR are allowed.
    for code, email in (
        (RoleCode.MANAGER, "manager.staff@example.com"),
        (RoleCode.ADMINISTRATOR, "admin.staff@example.com"),
    ):
        staff = _staff_user(code, email=email)
        staff_request = _request(user=staff)
        assert admin.has_module_permission(staff_request) is True
        assert admin.has_view_permission(staff_request) is True


# --- schedule deactivation action (workflow-backed + audited) ------------------


@pytest.mark.django_db
def test_schedule_admin_exposes_only_the_deactivate_action():
    admin = AppointmentScheduleAdmin(AppointmentSchedule, AdminSite())
    request = _request(user=_staff_user())

    actions = admin.get_actions(request)
    assert "deactivate_schedules" in actions
    # No unaudited bulk delete is offered.
    assert "delete_selected" not in actions


@pytest.mark.django_db
def test_deactivate_action_renders_confirmation_before_mutating():
    schedule = _make_schedule()
    client = _admin_client(_staff_user())

    response = client.post(
        _changelist_url(),
        {"action": "deactivate_schedules", "_selected_action": [str(schedule.pk)]},
    )

    # First pass is a confirmation page, not a mutation.
    assert response.status_code == 200
    assert _DEACTIVATE_TEMPLATE in [template.name for template in response.templates]
    schedule.refresh_from_db()
    assert schedule.is_active is True
    assert not ActivityLog.objects.filter(
        action="appointment.schedule.deactivated"
    ).exists()


@pytest.mark.django_db
def test_confirmed_deactivate_delegates_to_workflow_and_audits():
    schedule = _make_schedule()
    admin_user = _staff_user(RoleCode.ADMINISTRATOR, email="admin.deactivate@example.com")
    client = _admin_client(admin_user)

    response = client.post(
        _changelist_url(),
        {
            "action": "deactivate_schedules",
            "_selected_action": [str(schedule.pk)],
            "post": "yes",
        },
    )

    # A completed action redirects back to the changelist.
    assert response.status_code in (200, 302)
    schedule.refresh_from_db()
    assert schedule.is_active is False
    log = ActivityLog.objects.get(action="appointment.schedule.deactivated")
    assert log.entity_type == "AppointmentSchedule"
    assert log.entity_id == str(schedule.pk)
    assert log.details["schedule_id"] == schedule.pk
    assert log.details["changes"]["is_active"] == {"from": True, "to": False}


@pytest.mark.django_db
def test_confirmed_deactivate_skips_already_inactive_schedules():
    schedule = _make_schedule(is_active=False)
    client = _admin_client(_staff_user())

    client.post(
        _changelist_url(),
        {
            "action": "deactivate_schedules",
            "_selected_action": [str(schedule.pk)],
            "post": "yes",
        },
    )

    schedule.refresh_from_db()
    assert schedule.is_active is False
    # No redundant audit row for an already-inactive schedule.
    assert not ActivityLog.objects.filter(
        action="appointment.schedule.deactivated"
    ).exists()


@pytest.mark.django_db
def test_non_role_staff_cannot_reach_appointment_admin():
    applicant_staff = _staff_user(RoleCode.APPLICANT, email="applicant.staff@example.com")
    client = _admin_client(applicant_staff)

    # The changelist is refused (403) for a staff user without the role.
    response = client.get(_changelist_url())
    assert response.status_code == 403

