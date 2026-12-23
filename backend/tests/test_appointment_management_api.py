"""Appointment management API — Stages 1–5.

Stage 1 exercises the read endpoints end-to-end through the DRF test client
(session auth): schedule visibility and active-schedule selection, slot date
validation and filtering (past / inactive / expired / fully booked), applicant
access to their own bookings and isolation from other applicants, staff access
to the whole book, pagination and detail ownership restrictions.

Stage 2 exercises atomic booking creation (``POST /api/appointments/``):
successful applicant/staff bookings, authorization and ownership denial,
field validation, server-controlled field protection, eligibility (draft and
terminal rejection), slot validity (past / inactive / expired / full), duplicate
prevention, exact-once capacity increment, audit creation and rollback, and two
genuine concurrency races (final slot and duplicate booking).

Stage 3 exercises the lifecycle transitions (``POST /api/appointments/{id}/
{cancel,complete,no-show}/``): applicant/staff cancellation, ownership and role
denial, completion and no-show, exact-once capacity release on cancellation and
preservation on completion/no-show, terminal-state and repeated-action
rejection, audit contents and rollback, plus two concurrency races (double
cancellation and cancellation racing completion).

Stage 4 exercises atomic rescheduling (``PATCH /api/appointments/{id}/``):
applicant/staff rescheduling, ownership and role denial, terminal rejection,
same-slot no-op, exact-once capacity transfer between the old and the target
slot, target-slot validation (missing / invalid / past / inactive / expired /
full), server-controlled field protection, audit contents and rollback, plus
four concurrency races (same final slot, opposing swaps, cancellation racing
rescheduling and completion racing rescheduling).

Stage 5 exercises schedule configuration (``POST`` / ``PATCH
/api/appointments/schedule/``): role-gated create/update, field and cross-field
validation, overlapping-active-schedule rejection, booked-slot preservation,
bounded idempotent slot generation (working days, office hours, past-slot
exclusion, capacity never overwritten) and schedule/slot generation audit with
rollback, plus a concurrent-generation race.
"""

import itertools
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta

import pytest
from django.db import connections
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserAccount
from apps.accounts.roles import RoleCode
from apps.applications.models import (
    Application,
    ApplicationParticipant,
    ApplicationStatus,
    ParticipantRole,
)
from apps.appointments.models import (
    AppointmentSchedule,
    AppointmentSlot,
    OfficeAppointment,
)
from apps.appointments import workflow as appointment_workflow
from apps.appointments.serializers import AppointmentScheduleWriteSerializer
from apps.audit.models import ActivityLog
from tests.helpers import (
    authenticated_client,
    make_application,
    make_application_type,
    make_user_for_role,
)


# --- builders -----------------------------------------------------------------

_TYPE_SEQ = itertools.count(1)


def _owned_application(owner):
    # A fresh, uniquely-named type per application: ``ApplicationType`` has
    # unique ``name``/``code`` and one test may build several applications.
    application_type = make_application_type(
        name=f"Appointment type {next(_TYPE_SEQ)}",
        code=f"APPT-{next(_TYPE_SEQ)}",
    )
    application = make_application(application_type=application_type)
    ApplicationParticipant.objects.create(
        application=application,
        person=owner.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    return application


def _schedule(**kwargs):
    today = timezone.localdate()
    defaults = {
        "name": "Main office",
        "working_days": [0, 1, 2, 3, 4, 5, 6],
        "start_time": time(8, 0),
        "end_time": time(17, 0),
        "slot_duration_minutes": 30,
        "default_capacity": 3,
        "effective_from": today - timedelta(days=30),
        "is_active": True,
    }
    defaults.update(kwargs)
    return AppointmentSchedule.objects.create(**defaults)


def _slot(schedule, slot_date, *, start=time(9, 0), end=time(9, 30), capacity=3, booked_count=0):
    return AppointmentSlot.objects.create(
        schedule=schedule,
        date=slot_date,
        start_time=start,
        end_time=end,
        capacity=capacity,
        booked_count=booked_count,
    )


def _appointment(slot, application, **kwargs):
    return OfficeAppointment.objects.create(slot=slot, application=application, **kwargs)


def _eligible_application(owner, *, status=ApplicationStatus.SUBMITTED):
    """An owned application in a bookable (submitted, non-terminal) state."""
    application = _owned_application(owner)
    Application.objects.filter(pk=application.pk).update(status=status)
    application.status = status
    return application


def _book(client, *, slot, application, purpose="Document verification", **extra):
    payload = {"slot": slot.pk, "application": application.pk, "purpose": purpose}
    payload.update(extra)
    return client.post(reverse("appointment-list"), payload, content_type="application/json")


def _book_ids(client, *, slot_id, application_id, purpose="Document verification", **extra):
    payload = {"slot": slot_id, "application": application_id, "purpose": purpose}
    payload.update(extra)
    return client.post(reverse("appointment-list"), payload, content_type="application/json")


# --- schedule -----------------------------------------------------------------


@pytest.mark.django_db
def test_schedule_visible_to_manager_and_administrator():
    schedule = _schedule()
    for code in (RoleCode.MANAGER, RoleCode.ADMINISTRATOR):
        client = authenticated_client(make_user_for_role(code))
        response = client.get(reverse("appointment-schedule"))
        assert response.status_code == 200
        assert response.json()["id"] == schedule.pk


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [RoleCode.APPLICANT, RoleCode.REGISTRATION_OFFICER, RoleCode.CADASTRAL_SURVEYOR],
)
def test_schedule_hidden_from_non_office_roles(code):
    _schedule()
    client = authenticated_client(make_user_for_role(code))
    assert client.get(reverse("appointment-schedule")).status_code == 403


@pytest.mark.django_db
def test_schedule_returns_null_when_no_active_schedule():
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = client.get(reverse("appointment-schedule"))
    assert response.status_code == 200
    assert response.json() is None


@pytest.mark.django_db
def test_schedule_selects_most_recent_effective_schedule():
    today = timezone.localdate()
    _schedule(name="Older", effective_from=today - timedelta(days=60))
    newer = _schedule(name="Newer", effective_from=today - timedelta(days=10))
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    assert client.get(reverse("appointment-schedule")).json()["id"] == newer.pk


@pytest.mark.django_db
def test_schedule_excludes_inactive_and_future_schedule():
    today = timezone.localdate()
    _schedule(name="Inactive", is_active=False)
    _schedule(name="Future", effective_from=today + timedelta(days=1))
    client = authenticated_client(make_user_for_role(RoleCode.ADMINISTRATOR))
    assert client.get(reverse("appointment-schedule")).json() is None


@pytest.mark.django_db
def test_schedule_excludes_expired_schedule():
    today = timezone.localdate()
    _schedule(
        name="Expired",
        effective_from=today - timedelta(days=60),
        effective_to=today - timedelta(days=1),
    )
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    assert client.get(reverse("appointment-schedule")).json() is None


# --- slots --------------------------------------------------------------------


@pytest.mark.django_db
def test_slots_require_date_parameter():
    client = authenticated_client(make_user_for_role(RoleCode.APPLICANT))
    response = client.get(reverse("appointment-slots"))
    assert response.status_code == 400
    assert "date" in response.json()


@pytest.mark.django_db
def test_slots_reject_invalid_date():
    client = authenticated_client(make_user_for_role(RoleCode.APPLICANT))
    response = client.get(reverse("appointment-slots"), {"date": "not-a-date"})
    assert response.status_code == 400
    assert "date" in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [
        RoleCode.APPLICANT,
        RoleCode.REGISTRATION_OFFICER,
        RoleCode.MANAGER,
        RoleCode.ADMINISTRATOR,
    ],
)
def test_slots_visible_to_authorized_roles(code):
    tomorrow = timezone.localdate() + timedelta(days=1)
    _slot(_schedule(), tomorrow)
    client = authenticated_client(make_user_for_role(code))
    response = client.get(reverse("appointment-slots"), {"date": tomorrow.isoformat()})
    assert response.status_code == 200


@pytest.mark.django_db
def test_slots_forbidden_for_surveyor():
    tomorrow = timezone.localdate() + timedelta(days=1)
    client = authenticated_client(make_user_for_role(RoleCode.CADASTRAL_SURVEYOR))
    response = client.get(reverse("appointment-slots"), {"date": tomorrow.isoformat()})
    assert response.status_code == 403


@pytest.mark.django_db
def test_slots_return_future_slot_and_exclude_past_date():
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)
    _slot(_schedule(), tomorrow, start=time(9, 0), end=time(9, 30))
    client = authenticated_client(make_user_for_role(RoleCode.APPLICANT))

    rows = client.get(reverse("appointment-slots"), {"date": tomorrow.isoformat()}).json()
    assert len(rows) == 1
    assert rows[0]["date"] == tomorrow.isoformat()
    assert rows[0]["remaining_capacity"] == 3

    past = client.get(
        reverse("appointment-slots"), {"date": (today - timedelta(days=1)).isoformat()}
    )
    assert past.json() == []


@pytest.mark.django_db
def test_slots_exclude_elapsed_slot_today():
    today = timezone.localdate()
    # A slot at the very start of the day is always at/behind the current clock.
    _slot(_schedule(), today, start=time(0, 0), end=time(0, 30))
    client = authenticated_client(make_user_for_role(RoleCode.APPLICANT))
    rows = client.get(reverse("appointment-slots"), {"date": today.isoformat()}).json()
    assert rows == []


@pytest.mark.django_db
def test_slots_exclude_inactive_and_expired_schedule():
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)
    inactive = _schedule(name="Inactive", is_active=False)
    _slot(inactive, tomorrow)
    expired = _schedule(
        name="Expired",
        effective_from=today - timedelta(days=60),
        effective_to=today - timedelta(days=1),
    )
    _slot(expired, tomorrow)
    client = authenticated_client(make_user_for_role(RoleCode.APPLICANT))
    rows = client.get(reverse("appointment-slots"), {"date": tomorrow.isoformat()}).json()
    assert rows == []


@pytest.mark.django_db
def test_slots_exclude_fully_booked_slot():
    tomorrow = timezone.localdate() + timedelta(days=1)
    schedule = _schedule()
    _slot(schedule, tomorrow, start=time(9, 0), end=time(9, 30), capacity=2, booked_count=2)
    _slot(schedule, tomorrow, start=time(9, 30), end=time(10, 0), capacity=2, booked_count=1)
    client = authenticated_client(make_user_for_role(RoleCode.APPLICANT))
    rows = client.get(reverse("appointment-slots"), {"date": tomorrow.isoformat()}).json()
    assert len(rows) == 1
    assert rows[0]["start_time"].startswith("09:30")


# --- mine ---------------------------------------------------------------------


@pytest.mark.django_db
def test_mine_returns_own_appointment_in_restricted_shape():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    slot = _slot(_schedule(), timezone.localdate() + timedelta(days=1))
    appointment = _appointment(slot, application, purpose="Document verification")
    client = authenticated_client(applicant)

    body = client.get(reverse("appointment-mine")).json()
    assert body["count"] == 1
    row = body["results"][0]
    assert row["id"] == appointment.pk
    assert row["application_reference"] == application.reference_number
    assert row["primary_applicant_name"] == applicant.person.full_name
    # Restricted shape: internal notes and the booking officer are withheld.
    assert "notes" not in row
    assert "booked_by_name" not in row


@pytest.mark.django_db
def test_mine_isolates_other_applicants():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    other = make_user_for_role(RoleCode.APPLICANT, email="other@example.com")
    other_application = _owned_application(other)
    slot = _slot(_schedule(), timezone.localdate() + timedelta(days=1))
    _appointment(slot, other_application)

    client = authenticated_client(applicant)
    body = client.get(reverse("appointment-mine")).json()
    assert body["count"] == 0


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR],
)
def test_mine_forbidden_for_office_roles(code):
    client = authenticated_client(make_user_for_role(code))
    assert client.get(reverse("appointment-mine")).status_code == 403


@pytest.mark.django_db
def test_mine_is_paginated():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    schedule = _schedule()
    day = timezone.localdate() + timedelta(days=1)
    for index in range(2):
        _appointment(
            _slot(schedule, day, start=time(9 + index, 0), end=time(9 + index, 30)),
            application,
        )

    client = authenticated_client(applicant)
    body = client.get(reverse("appointment-mine"), {"page_size": 1}).json()
    assert body["count"] == 2
    assert len(body["results"]) == 1


# --- list ---------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR],
)
def test_list_office_roles_see_all_appointments(code):
    owner = make_user_for_role(RoleCode.APPLICANT)
    slot = _slot(_schedule(), timezone.localdate() + timedelta(days=1))
    appointment = _appointment(slot, _owned_application(owner))

    client = authenticated_client(make_user_for_role(code))
    body = client.get(reverse("appointment-list")).json()
    assert body["count"] == 1
    assert body["results"][0]["id"] == appointment.pk
    # The office shape exposes the full record, including notes/officer.
    assert "notes" in body["results"][0]


@pytest.mark.django_db
@pytest.mark.parametrize("code", [RoleCode.APPLICANT, RoleCode.CADASTRAL_SURVEYOR])
def test_list_forbidden_for_non_office_roles(code):
    client = authenticated_client(make_user_for_role(code))
    assert client.get(reverse("appointment-list")).status_code == 403


@pytest.mark.django_db
def test_list_is_paginated_and_filterable_by_status():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(owner)
    schedule = _schedule()
    day = timezone.localdate() + timedelta(days=1)
    _appointment(_slot(schedule, day, start=time(9, 0), end=time(9, 30)), application)
    _appointment(
        _slot(schedule, day, start=time(9, 30), end=time(10, 0)),
        application,
        status="CANCELLED",
    )

    client = authenticated_client(make_user_for_role(RoleCode.REGISTRATION_OFFICER))
    paginated = client.get(reverse("appointment-list"), {"page_size": 1}).json()
    assert paginated["count"] == 2
    assert len(paginated["results"]) == 1

    filtered = client.get(reverse("appointment-list"), {"status": "CANCELLED"}).json()
    assert filtered["count"] == 1
    assert filtered["results"][0]["status"] == "CANCELLED"


# --- detail & identity safety -------------------------------------------------


@pytest.mark.django_db
def test_detail_staff_can_view_any_appointment():
    owner = make_user_for_role(RoleCode.APPLICANT)
    slot = _slot(_schedule(), timezone.localdate() + timedelta(days=1))
    appointment = _appointment(slot, _owned_application(owner))

    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = client.get(reverse("appointment-detail", args=[appointment.pk]))
    assert response.status_code == 200
    assert response.json()["id"] == appointment.pk


@pytest.mark.django_db
def test_detail_applicant_own_ok_other_404():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    schedule = _schedule()
    own = _appointment(
        _slot(schedule, timezone.localdate() + timedelta(days=1)),
        _owned_application(applicant),
    )
    other_user = make_user_for_role(RoleCode.APPLICANT, email="other2@example.com")
    other = _appointment(
        _slot(schedule, timezone.localdate() + timedelta(days=2)),
        _owned_application(other_user),
    )

    client = authenticated_client(applicant)
    assert client.get(reverse("appointment-detail", args=[own.pk])).status_code == 200
    # Another applicant's booking is hidden as 404 (no existence leak).
    assert client.get(reverse("appointment-detail", args=[other.pk])).status_code == 404


@pytest.mark.django_db
def test_detail_missing_and_invalid_ids_return_404():
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    assert client.get(reverse("appointment-detail", args=[999999])).status_code == 404
    # A non-numeric id never matches the numeric detail route.
    assert client.get("/api/appointments/not-a-number/").status_code == 404


@pytest.mark.django_db
def test_anonymous_access_is_denied():
    client = Client()
    assert client.get(reverse("appointment-list")).status_code in (401, 403)
    assert client.get(reverse("appointment-mine")).status_code in (401, 403)
    assert client.get(reverse("appointment-schedule")).status_code in (401, 403)


# ==============================================================================
# Stage 2 — atomic booking creation
# ==============================================================================


def _tomorrow():
    return timezone.localdate() + timedelta(days=1)


# --- successful bookings ------------------------------------------------------


@pytest.mark.django_db
def test_applicant_books_own_application():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow())

    response = _book(authenticated_client(applicant), slot=slot, application=application)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "BOOKED"
    assert body["application_id"] == application.pk

    appointment = OfficeAppointment.objects.get(pk=body["id"])
    assert appointment.booked_by == applicant  # derived server-side
    assert appointment.status == "BOOKED"
    slot.refresh_from_db()
    assert slot.booked_count == 1
    # Booking never changes the application's workflow status.
    application.refresh_from_db()
    assert application.status == ApplicationStatus.SUBMITTED


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR],
)
def test_office_role_books_for_eligible_application(code):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow())
    staff = make_user_for_role(code)

    response = _book(authenticated_client(staff), slot=slot, application=application)

    assert response.status_code == 201
    assert response.json()["status"] == "BOOKED"
    assert OfficeAppointment.objects.get().booked_by == staff


# --- authorization ------------------------------------------------------------


@pytest.mark.django_db
def test_applicant_cannot_book_another_persons_application():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    other = make_user_for_role(RoleCode.APPLICANT, email="owner-other@example.com")
    application = _eligible_application(other)
    slot = _slot(_schedule(), _tomorrow())

    response = _book(authenticated_client(applicant), slot=slot, application=application)

    assert response.status_code == 403
    assert OfficeAppointment.objects.count() == 0
    slot.refresh_from_db()
    assert slot.booked_count == 0


@pytest.mark.django_db
def test_surveyor_cannot_book():
    application = _eligible_application(make_user_for_role(RoleCode.APPLICANT))
    slot = _slot(_schedule(), _tomorrow())
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)

    response = _book(authenticated_client(surveyor), slot=slot, application=application)

    assert response.status_code == 403
    assert OfficeAppointment.objects.count() == 0


@pytest.mark.django_db
def test_anonymous_cannot_book():
    application = _eligible_application(make_user_for_role(RoleCode.APPLICANT))
    slot = _slot(_schedule(), _tomorrow())
    client = Client()

    response = _book(client, slot=slot, application=application)

    assert response.status_code in (401, 403)
    assert OfficeAppointment.objects.count() == 0


# --- request validation -------------------------------------------------------


@pytest.mark.django_db
def test_missing_fields_are_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow())
    client = authenticated_client(applicant)

    missing_slot = client.post(
        reverse("appointment-list"),
        {"application": application.pk, "purpose": "x"},
        content_type="application/json",
    )
    assert missing_slot.status_code == 400
    assert "slot" in missing_slot.json()

    missing_application = client.post(
        reverse("appointment-list"),
        {"slot": slot.pk, "purpose": "x"},
        content_type="application/json",
    )
    assert missing_application.status_code == 400
    assert "application" in missing_application.json()

    missing_purpose = client.post(
        reverse("appointment-list"),
        {"slot": slot.pk, "application": application.pk},
        content_type="application/json",
    )
    assert missing_purpose.status_code == 400
    assert "purpose" in missing_purpose.json()


@pytest.mark.django_db
def test_invalid_references_are_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    client = authenticated_client(applicant)

    bad_slot = _book_ids(client, slot_id=999999, application_id=application.pk)
    assert bad_slot.status_code == 400
    assert "slot" in bad_slot.json()

    bad_application = _book_ids(client, slot_id=_slot(_schedule(), _tomorrow()).pk, application_id=999999)
    assert bad_application.status_code == 400
    assert "application" in bad_application.json()


@pytest.mark.django_db
def test_client_cannot_override_server_controlled_fields():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5)
    staff = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = _book(
        authenticated_client(staff),
        slot=slot,
        application=application,
        booked_by=owner.pk,
        status="COMPLETED",
        booked_count=99,
        created_at="2000-01-01T00:00:00Z",
    )

    assert response.status_code == 201
    appointment = OfficeAppointment.objects.get()
    assert appointment.booked_by == staff  # derived, not the client value
    assert appointment.status == "BOOKED"  # not COMPLETED
    slot.refresh_from_db()
    assert slot.booked_count == 1  # not 99


# --- eligibility --------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    "status",
    [
        ApplicationStatus.DRAFT,
        ApplicationStatus.REJECTED,
        ApplicationStatus.COMPLETED,
        ApplicationStatus.WITHDRAWN,
    ],
)
def test_ineligible_application_is_rejected(status):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant, status=status)
    slot = _slot(_schedule(), _tomorrow())

    response = _book(authenticated_client(applicant), slot=slot, application=application)

    assert response.status_code == 400
    assert "application" in response.json()
    slot.refresh_from_db()
    assert slot.booked_count == 0


# --- slot validity ------------------------------------------------------------


@pytest.mark.django_db
def test_past_slot_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), timezone.localdate() - timedelta(days=1))

    response = _book(authenticated_client(applicant), slot=slot, application=application)

    assert response.status_code == 400
    assert "slot" in response.json()
    assert OfficeAppointment.objects.count() == 0


@pytest.mark.django_db
def test_inactive_schedule_slot_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(is_active=False), _tomorrow())

    response = _book(authenticated_client(applicant), slot=slot, application=application)

    assert response.status_code == 400
    assert "slot" in response.json()


@pytest.mark.django_db
def test_expired_schedule_slot_is_rejected():
    today = timezone.localdate()
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    schedule = _schedule(
        effective_from=today - timedelta(days=60),
        effective_to=today - timedelta(days=1),
    )
    slot = _slot(schedule, _tomorrow())

    response = _book(authenticated_client(applicant), slot=slot, application=application)

    assert response.status_code == 400
    assert "slot" in response.json()


@pytest.mark.django_db
def test_full_slot_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=2, booked_count=2)

    response = _book(authenticated_client(applicant), slot=slot, application=application)

    assert response.status_code == 400
    assert "slot" in response.json()
    assert OfficeAppointment.objects.count() == 0
    slot.refresh_from_db()
    assert slot.booked_count == 2


# --- duplicate prevention -----------------------------------------------------


@pytest.mark.django_db
def test_duplicate_active_booking_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    schedule = _schedule()
    slot1 = _slot(schedule, _tomorrow(), start=time(9, 0), end=time(9, 30))
    slot2 = _slot(schedule, _tomorrow(), start=time(9, 30), end=time(10, 0))
    client = authenticated_client(applicant)

    assert _book(client, slot=slot1, application=application).status_code == 201

    second = _book(client, slot=slot2, application=application)
    assert second.status_code == 400
    assert "application" in second.json()
    assert OfficeAppointment.objects.count() == 1
    slot2.refresh_from_db()
    assert slot2.booked_count == 0


# --- capacity -----------------------------------------------------------------


@pytest.mark.django_db
def test_capacity_increments_exactly_once():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)

    response = _book(authenticated_client(applicant), slot=slot, application=application)

    assert response.status_code == 201
    slot.refresh_from_db()
    assert slot.booked_count == 2
    assert OfficeAppointment.objects.filter(slot=slot).count() == 1


# --- audit --------------------------------------------------------------------


@pytest.mark.django_db
def test_booking_writes_audit_record():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow())
    staff = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = _book(authenticated_client(staff), slot=slot, application=application)

    assert response.status_code == 201
    log = ActivityLog.objects.get()
    assert log.entity_type == "OfficeAppointment"
    assert log.entity_id == str(response.json()["id"])
    assert log.action == "appointment.booked"
    assert log.application_id == application.pk
    assert log.actor == staff
    assert log.details["slot_id"] == slot.pk
    assert log.details["booked_by"] == staff.pk


@pytest.mark.django_db
def test_audit_failure_rolls_back_booking_and_capacity(monkeypatch):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow())

    def boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.appointments.views.log_activity", boom)

    with pytest.raises(RuntimeError):
        _book(authenticated_client(applicant), slot=slot, application=application)

    assert OfficeAppointment.objects.count() == 0
    assert ActivityLog.objects.count() == 0
    slot.refresh_from_db()
    assert slot.booked_count == 0


# --- concurrency (real transactions, separate connections) --------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_bookings_do_not_exceed_final_slot_capacity():
    slot = _slot(_schedule(), _tomorrow(), capacity=1)

    owner_a = make_user_for_role(RoleCode.APPLICANT)
    owner_b = make_user_for_role(RoleCode.APPLICANT, email="race-b@example.com")
    application_a = _eligible_application(owner_a)
    application_b = _eligible_application(owner_b)

    slot_id = slot.pk
    plan = [(owner_a.pk, application_a.pk), (owner_b.pk, application_b.pk)]
    barrier = threading.Barrier(2, timeout=15)

    def worker(user_id, application_id):
        user = UserAccount.objects.get(pk=user_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return _book_ids(
                client, slot_id=slot_id, application_id=application_id
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker, u, a) for u, a in plan]
        statuses = sorted(f.result() for f in futures)

    assert statuses == [201, 400]
    slot.refresh_from_db()
    assert slot.booked_count == 1
    assert OfficeAppointment.objects.count() == 1


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_duplicate_booking_creates_only_one():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    schedule = _schedule()
    slot_a = _slot(schedule, _tomorrow(), start=time(9, 0), end=time(9, 30), capacity=5)
    slot_b = _slot(schedule, _tomorrow(), start=time(9, 30), end=time(10, 0), capacity=5)

    applicant_id = applicant.pk
    application_id = application.pk
    slot_ids = (slot_a.pk, slot_b.pk)
    barrier = threading.Barrier(2, timeout=15)

    def worker(slot_id):
        user = UserAccount.objects.get(pk=applicant_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return _book_ids(
                client, slot_id=slot_id, application_id=application_id
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker, slot_id) for slot_id in slot_ids]
        statuses = sorted(f.result() for f in futures)

    assert statuses == [201, 400]
    assert OfficeAppointment.objects.filter(application_id=application_id).count() == 1


# ==============================================================================
# Stage 3 — cancellation and lifecycle transitions
# ==============================================================================


_TRANSITION_ROUTES = {
    "cancel": "appointment-cancel",
    "complete": "appointment-complete",
    "no-show": "appointment-no-show",
}


def _booked(slot, application, *, booked_by=None, status="BOOKED", notes=""):
    """A booking created directly, so lifecycle tests start from a known state."""
    return OfficeAppointment.objects.create(
        slot=slot,
        application=application,
        booked_by=booked_by,
        purpose="Document verification",
        status=status,
        notes=notes,
    )


def _transition(client, action, appointment_id, **extra):
    return client.post(
        reverse(_TRANSITION_ROUTES[action], args=[appointment_id]),
        extra,
        content_type="application/json",
    )


def _cancel_req(client, appointment_id, **extra):
    return _transition(client, "cancel", appointment_id, **extra)


def _complete_req(client, appointment_id):
    return _transition(client, "complete", appointment_id)


def _no_show_req(client, appointment_id):
    return _transition(client, "no-show", appointment_id)


# --- successful cancellations -------------------------------------------------


@pytest.mark.django_db
def test_applicant_cancels_own_appointment():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=applicant)

    response = _cancel_req(
        authenticated_client(applicant), appointment.pk, reason="Change of plans"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    appointment.refresh_from_db()
    assert appointment.status == "CANCELLED"
    assert "Change of plans" in appointment.notes  # stored in existing notes field
    slot.refresh_from_db()
    assert slot.booked_count == 0
    # Cancelling never changes the application's workflow status.
    application.refresh_from_db()
    assert application.status == ApplicationStatus.SUBMITTED


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR],
)
def test_staff_cancels_any_booked_appointment(code):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner)
    staff = make_user_for_role(code)

    response = _cancel_req(authenticated_client(staff), appointment.pk)

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    slot.refresh_from_db()
    assert slot.booked_count == 0


# --- ownership / role denial --------------------------------------------------


@pytest.mark.django_db
def test_applicant_cannot_cancel_another_persons_appointment():
    owner = make_user_for_role(RoleCode.APPLICANT)
    other = make_user_for_role(RoleCode.APPLICANT, email="other-owner@example.com")
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner)

    response = _cancel_req(authenticated_client(other), appointment.pk)

    # Another applicant's booking is inaccessible, so it retains the read
    # endpoints' 404 behaviour rather than leaking existence with a 403.
    assert response.status_code == 404
    appointment.refresh_from_db()
    assert appointment.status == "BOOKED"
    slot.refresh_from_db()
    assert slot.booked_count == 1


@pytest.mark.django_db
@pytest.mark.parametrize("action", ["cancel", "complete", "no-show"])
def test_surveyor_cannot_drive_lifecycle(action):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)

    response = _transition(authenticated_client(surveyor), action, appointment.pk)

    assert response.status_code == 403
    appointment.refresh_from_db()
    assert appointment.status == "BOOKED"


@pytest.mark.django_db
@pytest.mark.parametrize("action", ["cancel", "complete", "no-show"])
def test_anonymous_cannot_drive_lifecycle(action):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner)

    response = _transition(Client(), action, appointment.pk)

    assert response.status_code in (401, 403)
    appointment.refresh_from_db()
    assert appointment.status == "BOOKED"


# --- completion / no-show -----------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR],
)
def test_staff_completes_booked_appointment(code):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner)
    staff = make_user_for_role(code)

    response = _complete_req(authenticated_client(staff), appointment.pk)

    assert response.status_code == 200
    assert response.json()["status"] == "COMPLETED"
    appointment.refresh_from_db()
    assert appointment.status == "COMPLETED"
    slot.refresh_from_db()
    assert slot.booked_count == 1  # reservation consumed, not released


@pytest.mark.django_db
def test_staff_marks_no_show():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner)
    staff = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = _no_show_req(authenticated_client(staff), appointment.pk)

    assert response.status_code == 200
    assert response.json()["status"] == "NO_SHOW"
    appointment.refresh_from_db()
    assert appointment.status == "NO_SHOW"
    slot.refresh_from_db()
    assert slot.booked_count == 1


@pytest.mark.django_db
@pytest.mark.parametrize("action", ["complete", "no-show"])
def test_applicant_cannot_complete_or_no_show(action):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=applicant)

    response = _transition(authenticated_client(applicant), action, appointment.pk)

    assert response.status_code == 403
    appointment.refresh_from_db()
    assert appointment.status == "BOOKED"


# --- capacity accounting ------------------------------------------------------


@pytest.mark.django_db
def test_cancellation_releases_capacity_exactly_once():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=2)
    appointment = _booked(slot, application, booked_by=applicant)

    response = _cancel_req(authenticated_client(applicant), appointment.pk)

    assert response.status_code == 200
    slot.refresh_from_db()
    assert slot.booked_count == 1  # exactly one released, not two


@pytest.mark.django_db
@pytest.mark.parametrize(
    "action,expected",
    [("complete", "COMPLETED"), ("no-show", "NO_SHOW")],
)
def test_completion_and_no_show_preserve_capacity(action, expected):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=3, booked_count=2)
    appointment = _booked(slot, application, booked_by=owner)
    staff = make_user_for_role(RoleCode.MANAGER)

    response = _transition(authenticated_client(staff), action, appointment.pk)

    assert response.status_code == 200
    appointment.refresh_from_db()
    assert appointment.status == expected
    slot.refresh_from_db()
    assert slot.booked_count == 2  # untouched


@pytest.mark.django_db
def test_repeated_cancellation_does_not_decrement_twice():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=applicant)
    client = authenticated_client(applicant)

    assert _cancel_req(client, appointment.pk).status_code == 200
    second = _cancel_req(client, appointment.pk)

    assert second.status_code == 400
    assert "status" in second.json()
    slot.refresh_from_db()
    assert slot.booked_count == 0
    appointment.refresh_from_db()
    assert appointment.status == "CANCELLED"


# --- terminal / invalid transitions -------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("terminal", ["CANCELLED", "COMPLETED", "NO_SHOW"])
@pytest.mark.parametrize("action", ["cancel", "complete", "no-show"])
def test_terminal_appointment_cannot_transition(terminal, action):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner, status=terminal)
    staff = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = _transition(authenticated_client(staff), action, appointment.pk)

    assert response.status_code == 400
    appointment.refresh_from_db()
    assert appointment.status == terminal
    slot.refresh_from_db()
    assert slot.booked_count == 1  # a rejected move has no capacity side effect


@pytest.mark.django_db
def test_applicant_cannot_cancel_already_terminal_appointment():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=applicant, status="CANCELLED")

    response = _cancel_req(authenticated_client(applicant), appointment.pk)

    assert response.status_code == 400
    slot.refresh_from_db()
    assert slot.booked_count == 1


# --- audit --------------------------------------------------------------------


@pytest.mark.django_db
def test_cancellation_writes_audit_record():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=applicant)

    response = _cancel_req(
        authenticated_client(applicant), appointment.pk, reason="Travelling"
    )

    assert response.status_code == 200
    log = ActivityLog.objects.get()
    assert log.entity_type == "OfficeAppointment"
    assert log.entity_id == str(appointment.pk)
    assert log.action == "appointment.cancelled"
    assert log.application_id == application.pk
    assert log.actor == applicant
    assert log.details["from"] == "BOOKED"
    assert log.details["to"] == "CANCELLED"
    assert log.details["actor"] == applicant.pk
    assert log.details["actor_role"] == RoleCode.APPLICANT
    assert log.details["slot_id"] == slot.pk
    assert log.details["reason"] == "Travelling"
    assert log.details["slot_booked_count"] == 0


@pytest.mark.django_db
def test_completion_writes_audit_record():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner)
    staff = make_user_for_role(RoleCode.MANAGER)

    response = _complete_req(authenticated_client(staff), appointment.pk)

    assert response.status_code == 200
    log = ActivityLog.objects.get()
    assert log.entity_type == "OfficeAppointment"
    assert log.action == "appointment.completed"
    assert log.application_id == application.pk
    assert log.actor == staff
    assert log.details["from"] == "BOOKED"
    assert log.details["to"] == "COMPLETED"
    assert log.details["actor_role"] == RoleCode.MANAGER
    assert log.details["slot_id"] == slot.pk


@pytest.mark.django_db
def test_audit_failure_rolls_back_cancellation_status_and_capacity(monkeypatch):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=applicant)

    def boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    # The audit write lives in the workflow service; a failure there must roll
    # the status flip and the capacity release back together.
    monkeypatch.setattr("apps.appointments.workflow.log_activity", boom)

    with pytest.raises(RuntimeError):
        _cancel_req(authenticated_client(applicant), appointment.pk)

    appointment.refresh_from_db()
    assert appointment.status == "BOOKED"
    slot.refresh_from_db()
    assert slot.booked_count == 1
    assert ActivityLog.objects.count() == 0


# --- concurrency (real transactions, separate connections) --------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_cancellations_release_capacity_once():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=applicant)

    applicant_id = applicant.pk
    appointment_id = appointment.pk
    barrier = threading.Barrier(2, timeout=15)

    def worker():
        user = UserAccount.objects.get(pk=applicant_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return _cancel_req(client, appointment_id).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        statuses = sorted(f.result() for f in futures)

    assert statuses == [200, 400]
    slot.refresh_from_db()
    assert slot.booked_count == 0  # released exactly once
    appointment.refresh_from_db()
    assert appointment.status == "CANCELLED"
    assert OfficeAppointment.objects.filter(pk=appointment_id).count() == 1


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_cancellation_racing_completion_yields_one_terminal_state():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    slot = _slot(_schedule(), _tomorrow(), capacity=5, booked_count=1)
    appointment = _booked(slot, application, booked_by=owner)
    staff = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    staff_id = staff.pk
    appointment_id = appointment.pk
    barrier = threading.Barrier(2, timeout=15)

    def worker(action):
        user = UserAccount.objects.get(pk=staff_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return _transition(client, action, appointment_id).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker, action) for action in ("cancel", "complete")]
        statuses = sorted(f.result() for f in futures)

    # Exactly one move wins; the loser re-reads the locked row and is rejected.
    assert statuses == [200, 400]
    appointment.refresh_from_db()
    slot.refresh_from_db()
    assert appointment.status in ("CANCELLED", "COMPLETED")
    if appointment.status == "CANCELLED":
        assert slot.booked_count == 0  # the winning cancellation released it
    else:
        assert slot.booked_count == 1  # the winning completion preserved it


# ==============================================================================
# Stage 4 — atomic rescheduling
# ==============================================================================


def _reschedule(client, appointment_id, slot, **extra):
    """PATCH a reschedule, accepting a slot instance or a raw slot id."""
    payload = {"slot": getattr(slot, "pk", slot)}
    payload.update(extra)
    return client.patch(
        reverse("appointment-detail", args=[appointment_id]),
        payload,
        content_type="application/json",
    )


def _patch_raw(client, appointment_id, payload):
    return client.patch(
        reverse("appointment-detail", args=[appointment_id]),
        payload,
        content_type="application/json",
    )


def _two_slots(schedule, *, capacity=5, old_count=1, new_count=0):
    """Two distinct future slots on one schedule (the old and the target)."""
    tomorrow = _tomorrow()
    old_slot = _slot(
        schedule, tomorrow, start=time(9, 0), end=time(9, 30),
        capacity=capacity, booked_count=old_count,
    )
    new_slot = _slot(
        schedule, tomorrow, start=time(10, 0), end=time(10, 30),
        capacity=capacity, booked_count=new_count,
    )
    return old_slot, new_slot


# --- successful rescheduling --------------------------------------------------


@pytest.mark.django_db
def test_applicant_reschedules_own_appointment():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, new_slot)

    assert response.status_code == 200
    assert response.json()["slot"]["id"] == new_slot.pk
    appointment.refresh_from_db()
    assert appointment.slot_id == new_slot.pk
    old_slot.refresh_from_db()
    new_slot.refresh_from_db()
    assert old_slot.booked_count == 0
    assert new_slot.booked_count == 1
    # Rescheduling never changes the application's workflow status.
    application.refresh_from_db()
    assert application.status == ApplicationStatus.SUBMITTED


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER, RoleCode.ADMINISTRATOR],
)
def test_staff_reschedules_any_booked_appointment(code):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=owner)
    staff = make_user_for_role(code)

    response = _reschedule(authenticated_client(staff), appointment.pk, new_slot)

    assert response.status_code == 200
    appointment.refresh_from_db()
    assert appointment.slot_id == new_slot.pk
    old_slot.refresh_from_db()
    new_slot.refresh_from_db()
    assert old_slot.booked_count == 0
    assert new_slot.booked_count == 1


# --- ownership / role denial --------------------------------------------------


@pytest.mark.django_db
def test_applicant_cannot_reschedule_another_persons_appointment():
    owner = make_user_for_role(RoleCode.APPLICANT)
    other = make_user_for_role(RoleCode.APPLICANT, email="other-resched@example.com")
    application = _eligible_application(owner)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=owner)

    response = _reschedule(authenticated_client(other), appointment.pk, new_slot)

    # Another applicant's booking is inaccessible: the read endpoints' 404 is
    # retained rather than leaking existence with a 403.
    assert response.status_code == 404
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    old_slot.refresh_from_db()
    new_slot.refresh_from_db()
    assert old_slot.booked_count == 1
    assert new_slot.booked_count == 0


@pytest.mark.django_db
def test_surveyor_cannot_reschedule():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=owner)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)

    response = _reschedule(authenticated_client(surveyor), appointment.pk, new_slot)

    assert response.status_code == 403
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    new_slot.refresh_from_db()
    assert new_slot.booked_count == 0


@pytest.mark.django_db
def test_anonymous_cannot_reschedule():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=owner)

    response = _reschedule(Client(), appointment.pk, new_slot)

    assert response.status_code in (401, 403)
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    new_slot.refresh_from_db()
    assert new_slot.booked_count == 0


# --- target-slot validation ---------------------------------------------------


@pytest.mark.django_db
def test_missing_target_slot_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, _new = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _patch_raw(authenticated_client(applicant), appointment.pk, {})

    assert response.status_code == 400
    assert "slot" in response.json()
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk


@pytest.mark.django_db
@pytest.mark.parametrize("bad_slot", ["not-a-number", 999999])
def test_invalid_target_slot_is_rejected(bad_slot):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, _new = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, bad_slot)

    assert response.status_code == 400
    assert "slot" in response.json()
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    old_slot.refresh_from_db()
    assert old_slot.booked_count == 1


@pytest.mark.django_db
def test_full_target_slot_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    schedule = _schedule()
    tomorrow = _tomorrow()
    old_slot = _slot(
        schedule, tomorrow, start=time(9, 0), end=time(9, 30), capacity=5, booked_count=1
    )
    full_slot = _slot(
        schedule, tomorrow, start=time(10, 0), end=time(10, 30), capacity=1, booked_count=1
    )
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, full_slot)

    assert response.status_code == 400
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    old_slot.refresh_from_db()
    full_slot.refresh_from_db()
    assert old_slot.booked_count == 1  # old slot not released
    assert full_slot.booked_count == 1  # target not consumed


@pytest.mark.django_db
def test_past_target_slot_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    schedule = _schedule()
    yesterday = timezone.localdate() - timedelta(days=1)
    old_slot = _slot(
        schedule, _tomorrow(), start=time(9, 0), end=time(9, 30), capacity=5, booked_count=1
    )
    past_slot = _slot(
        schedule, yesterday, start=time(10, 0), end=time(10, 30), capacity=5, booked_count=0
    )
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, past_slot)

    assert response.status_code == 400
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    old_slot.refresh_from_db()
    past_slot.refresh_from_db()
    assert old_slot.booked_count == 1
    assert past_slot.booked_count == 0


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["inactive", "expired"])
def test_inactive_or_expired_target_schedule_is_rejected(mode):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    active = _schedule(name="Active office")
    old_slot = _slot(
        active, _tomorrow(), start=time(9, 0), end=time(9, 30), capacity=5, booked_count=1
    )
    if mode == "inactive":
        other = _schedule(name="Inactive office", is_active=False)
    else:
        other = _schedule(
            name="Expired office",
            effective_to=timezone.localdate() - timedelta(days=1),
        )
    target = _slot(
        other, _tomorrow(), start=time(11, 0), end=time(11, 30), capacity=5, booked_count=0
    )
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, target)

    assert response.status_code == 400
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    old_slot.refresh_from_db()
    target.refresh_from_db()
    assert old_slot.booked_count == 1
    assert target.booked_count == 0


# --- terminal appointments ----------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("terminal", ["CANCELLED", "COMPLETED", "NO_SHOW"])
def test_terminal_appointment_cannot_be_rescheduled(terminal):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=owner, status=terminal)
    staff = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = _reschedule(authenticated_client(staff), appointment.pk, new_slot)

    assert response.status_code == 400
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    assert appointment.status == terminal
    old_slot.refresh_from_db()
    new_slot.refresh_from_db()
    assert old_slot.booked_count == 1
    assert new_slot.booked_count == 0


# --- same-slot no-op ----------------------------------------------------------


@pytest.mark.django_db
def test_same_slot_reschedule_is_a_noop():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, _new = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, old_slot)

    assert response.status_code == 200
    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    old_slot.refresh_from_db()
    assert old_slot.booked_count == 1  # untouched
    assert ActivityLog.objects.count() == 0  # no audit row for a no-op


# --- capacity transfer --------------------------------------------------------


@pytest.mark.django_db
def test_reschedule_decrements_old_slot_exactly_once():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, new_slot = _two_slots(_schedule(), old_count=2, new_count=0)
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, new_slot)

    assert response.status_code == 200
    old_slot.refresh_from_db()
    assert old_slot.booked_count == 1  # exactly one released, not two


@pytest.mark.django_db
def test_reschedule_increments_new_slot_exactly_once():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, new_slot = _two_slots(_schedule(), old_count=1, new_count=1)
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, new_slot)

    assert response.status_code == 200
    new_slot.refresh_from_db()
    assert new_slot.booked_count == 2  # exactly one consumed


@pytest.mark.django_db
def test_reschedule_updates_slot_reference():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(authenticated_client(applicant), appointment.pk, new_slot)

    assert response.status_code == 200
    appointment.refresh_from_db()
    assert appointment.slot_id == new_slot.pk
    assert appointment.slot.pk == new_slot.pk


# --- server-controlled field protection ---------------------------------------


@pytest.mark.django_db
def test_reschedule_cannot_override_server_controlled_fields():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    other = make_user_for_role(RoleCode.APPLICANT, email="resched-owner@example.com")
    other_application = _eligible_application(other)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _patch_raw(
        authenticated_client(applicant),
        appointment.pk,
        {
            "slot": new_slot.pk,
            "application": other_application.pk,
            "booked_by": other.pk,
            "status": "CANCELLED",
            "booked_count": 99,
            "created_at": "2000-01-01T00:00:00Z",
            "purpose": "tampered",
        },
    )

    assert response.status_code == 200
    appointment.refresh_from_db()
    assert appointment.slot_id == new_slot.pk  # the one permitted change
    assert appointment.application_id == application.pk  # ignored
    assert appointment.booked_by_id == applicant.pk  # ignored
    assert appointment.status == "BOOKED"  # ignored
    assert appointment.purpose == "Document verification"  # ignored


# --- audit --------------------------------------------------------------------


@pytest.mark.django_db
def test_reschedule_writes_audit_record_with_old_and_new_slots():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=applicant)

    response = _reschedule(
        authenticated_client(applicant), appointment.pk, new_slot, reason="Office closed"
    )

    assert response.status_code == 200
    log = ActivityLog.objects.get()
    assert log.entity_type == "OfficeAppointment"
    assert log.action == "appointment.rescheduled"
    assert log.entity_id == str(appointment.pk)
    assert log.application_id == application.pk
    assert log.actor == applicant
    assert log.details["old_slot_id"] == old_slot.pk
    assert log.details["new_slot_id"] == new_slot.pk
    assert log.details["actor"] == applicant.pk
    assert log.details["actor_role"] == RoleCode.APPLICANT
    assert log.details["reason"] == "Office closed"


@pytest.mark.django_db
def test_audit_failure_rolls_back_reschedule_capacity_and_slot(monkeypatch):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(applicant)
    old_slot, new_slot = _two_slots(_schedule())
    appointment = _booked(old_slot, application, booked_by=applicant)

    def boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    # The audit write lives in the workflow service; a failure there must roll
    # the capacity transfer and the slot reference back together.
    monkeypatch.setattr("apps.appointments.workflow.log_activity", boom)

    with pytest.raises(RuntimeError):
        _reschedule(authenticated_client(applicant), appointment.pk, new_slot)

    appointment.refresh_from_db()
    assert appointment.slot_id == old_slot.pk
    old_slot.refresh_from_db()
    new_slot.refresh_from_db()
    assert old_slot.booked_count == 1
    assert new_slot.booked_count == 0
    assert ActivityLog.objects.count() == 0


# --- concurrency (real transactions, separate connections) --------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_reschedules_to_same_final_slot_do_not_exceed_capacity():
    schedule = _schedule()
    tomorrow = _tomorrow()
    target = _slot(
        schedule, tomorrow, start=time(11, 0), end=time(11, 30), capacity=1, booked_count=0
    )
    applicant = make_user_for_role(RoleCode.APPLICANT)

    appointment_ids = []
    for hour in (9, 10):
        application = _eligible_application(applicant)
        old = _slot(
            schedule, tomorrow, start=time(hour, 0), end=time(hour, 30),
            capacity=1, booked_count=1,
        )
        appointment_ids.append(_booked(old, application, booked_by=applicant).pk)

    applicant_id = applicant.pk
    target_id = target.pk
    barrier = threading.Barrier(2, timeout=15)

    def worker(appointment_id):
        user = UserAccount.objects.get(pk=applicant_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return client.patch(
                reverse("appointment-detail", args=[appointment_id]),
                {"slot": target_id},
                content_type="application/json",
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker, appointment_id) for appointment_id in appointment_ids]
        statuses = sorted(f.result() for f in futures)

    # The slot lock serialises the two moves; the second re-checks capacity.
    assert statuses == [200, 400]
    target.refresh_from_db()
    assert target.booked_count == 1  # capacity never exceeded
    moved = OfficeAppointment.objects.filter(slot_id=target_id).count()
    assert moved == 1


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_opposing_reschedules_do_not_deadlock():
    schedule = _schedule()
    tomorrow = _tomorrow()
    slot_a = _slot(
        schedule, tomorrow, start=time(9, 0), end=time(9, 30), capacity=2, booked_count=1
    )
    slot_b = _slot(
        schedule, tomorrow, start=time(10, 0), end=time(10, 30), capacity=2, booked_count=1
    )
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application_a = _eligible_application(applicant)
    application_b = _eligible_application(applicant)
    appointment_a = _booked(slot_a, application_a, booked_by=applicant)
    appointment_b = _booked(slot_b, application_b, booked_by=applicant)

    applicant_id = applicant.pk
    # Opposing swaps: A -> slot_b and B -> slot_a. Both lock the two slots in the
    # same ascending-pk order, so neither can deadlock the other.
    pairs = [(appointment_a.pk, slot_b.pk), (appointment_b.pk, slot_a.pk)]
    barrier = threading.Barrier(2, timeout=15)

    def worker(appointment_id, target_id):
        user = UserAccount.objects.get(pk=applicant_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return client.patch(
                reverse("appointment-detail", args=[appointment_id]),
                {"slot": target_id},
                content_type="application/json",
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker, appointment_id, target_id) for appointment_id, target_id in pairs]
        statuses = sorted(f.result() for f in futures)

    assert statuses == [200, 200]  # both swaps succeed; no deadlock/timeout
    slot_a.refresh_from_db()
    slot_b.refresh_from_db()
    assert slot_a.booked_count == 1
    assert slot_b.booked_count == 1
    assert OfficeAppointment.objects.get(pk=appointment_a.pk).slot_id == slot_b.pk
    assert OfficeAppointment.objects.get(pk=appointment_b.pk).slot_id == slot_a.pk


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_cancellation_racing_rescheduling_keeps_capacity_consistent():
    schedule = _schedule()
    tomorrow = _tomorrow()
    old_slot = _slot(
        schedule, tomorrow, start=time(9, 0), end=time(9, 30), capacity=3, booked_count=1
    )
    new_slot = _slot(
        schedule, tomorrow, start=time(10, 0), end=time(10, 30), capacity=3, booked_count=0
    )
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    appointment = _booked(old_slot, application, booked_by=owner)

    owner_id = owner.pk
    appointment_id = appointment.pk
    new_slot_id = new_slot.pk
    barrier = threading.Barrier(2, timeout=15)

    def cancel_worker():
        user = UserAccount.objects.get(pk=owner_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return client.post(
                reverse("appointment-cancel", args=[appointment_id]),
                {},
                content_type="application/json",
            ).status_code
        finally:
            connections.close_all()

    def reschedule_worker():
        user = UserAccount.objects.get(pk=owner_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return client.patch(
                reverse("appointment-detail", args=[appointment_id]),
                {"slot": new_slot_id},
                content_type="application/json",
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(cancel_worker), pool.submit(reschedule_worker)]
        statuses = sorted(f.result() for f in futures)

    assert all(code in (200, 400) for code in statuses)
    assert statuses.count(200) >= 1  # at least one move applied

    appointment.refresh_from_db()
    old_slot.refresh_from_db()
    new_slot.refresh_from_db()
    # Whatever interleaving won, total reserved capacity equals the number of
    # BOOKED appointments: no slot leaks a phantom reservation.
    assert old_slot.booked_count + new_slot.booked_count == OfficeAppointment.objects.filter(
        status="BOOKED"
    ).count()
    if appointment.status == "CANCELLED":
        assert old_slot.booked_count == 0
        assert new_slot.booked_count == 0
    else:
        assert appointment.status == "BOOKED"
        assert appointment.slot_id == new_slot.pk
        assert old_slot.booked_count == 0
        assert new_slot.booked_count == 1


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_completion_racing_rescheduling_yields_one_valid_terminal_state():
    schedule = _schedule()
    tomorrow = _tomorrow()
    old_slot = _slot(
        schedule, tomorrow, start=time(9, 0), end=time(9, 30), capacity=3, booked_count=1
    )
    new_slot = _slot(
        schedule, tomorrow, start=time(10, 0), end=time(10, 30), capacity=3, booked_count=0
    )
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _eligible_application(owner)
    appointment = _booked(old_slot, application, booked_by=owner)
    staff = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    staff_id = staff.pk
    owner_id = owner.pk
    appointment_id = appointment.pk
    new_slot_id = new_slot.pk
    barrier = threading.Barrier(2, timeout=15)

    def complete_worker():
        user = UserAccount.objects.get(pk=staff_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return client.post(
                reverse("appointment-complete", args=[appointment_id]),
                {},
                content_type="application/json",
            ).status_code
        finally:
            connections.close_all()

    def reschedule_worker():
        user = UserAccount.objects.get(pk=owner_id)
        client = authenticated_client(user)
        barrier.wait()
        try:
            return client.patch(
                reverse("appointment-detail", args=[appointment_id]),
                {"slot": new_slot_id},
                content_type="application/json",
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(complete_worker), pool.submit(reschedule_worker)]
        statuses = sorted(f.result() for f in futures)

    assert all(code in (200, 400) for code in statuses)
    assert statuses.count(200) >= 1

    appointment.refresh_from_db()
    old_slot.refresh_from_db()
    new_slot.refresh_from_db()
    assert OfficeAppointment.objects.filter(pk=appointment_id).count() == 1
    assert old_slot.booked_count >= 0
    assert new_slot.booked_count >= 0
    # Either the completion took effect (terminal) or the reschedule moved the
    # still-BOOKED appointment to the new slot — never both, never neither.
    if appointment.status == "COMPLETED":
        held = OfficeAppointment.objects.get(pk=appointment_id).slot
        assert held.booked_count >= 1  # occupancy retained
    else:
        assert appointment.status == "BOOKED"
        assert appointment.slot_id == new_slot.pk
        assert old_slot.booked_count == 0
        assert new_slot.booked_count == 1


# ==============================================================================
# Stage 5 — schedule configuration and slot generation
# ==============================================================================


def _schedule_payload(**overrides):
    """A valid create payload: 3 future days, 2 half-hour slots each → 6 slots."""
    today = timezone.localdate()
    payload = {
        "name": "Front office",
        "office_location": "City hall",
        "working_days": [0, 1, 2, 3, 4, 5, 6],
        "start_time": "08:00",
        "end_time": "09:00",
        "slot_duration_minutes": 30,
        "default_capacity": 3,
        "effective_from": (today + timedelta(days=1)).isoformat(),
        "effective_to": (today + timedelta(days=3)).isoformat(),
        "is_active": True,
    }
    payload.update(overrides)
    return payload


def _validated_schedule_attrs(**overrides):
    """The serializer-validated attrs the view would pass to the workflow."""
    serializer = AppointmentScheduleWriteSerializer(data=_schedule_payload(**overrides))
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _bounded_schedule(**overrides):
    """A directly-created schedule with a small (3-day) generation window."""
    today = timezone.localdate()
    defaults = {
        "name": "Config office",
        "working_days": [0, 1, 2, 3, 4, 5, 6],
        "start_time": time(8, 0),
        "end_time": time(9, 0),
        "slot_duration_minutes": 30,
        "default_capacity": 3,
        "effective_from": today + timedelta(days=1),
        "effective_to": today + timedelta(days=3),
        "is_active": True,
    }
    defaults.update(overrides)
    return AppointmentSchedule.objects.create(**defaults)


def _create_schedule_req(client, payload):
    return client.post(
        reverse("appointment-schedule"), payload, content_type="application/json"
    )


def _update_schedule_req(client, schedule_id, payload):
    return client.patch(
        reverse("appointment-schedule-detail", kwargs={"schedule_id": schedule_id}),
        payload,
        content_type="application/json",
    )


# --- create -------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("code", [RoleCode.MANAGER, RoleCode.ADMINISTRATOR])
def test_office_role_creates_schedule(code):
    actor = make_user_for_role(code)
    client = authenticated_client(actor)

    response = _create_schedule_req(client, _schedule_payload())

    assert response.status_code == 201
    body = response.json()
    schedule = AppointmentSchedule.objects.get(pk=body["id"])
    assert schedule.created_by_id == actor.pk
    assert schedule.is_active is True
    # 3 future days × 2 half-hour slots.
    assert schedule.slots.count() == 6


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code", [RoleCode.APPLICANT, RoleCode.REGISTRATION_OFFICER, RoleCode.CADASTRAL_SURVEYOR]
)
def test_non_office_role_cannot_create_schedule(code):
    client = authenticated_client(make_user_for_role(code))
    assert _create_schedule_req(client, _schedule_payload()).status_code == 403


@pytest.mark.django_db
def test_anonymous_cannot_create_schedule():
    client = Client()
    assert _create_schedule_req(client, _schedule_payload()).status_code in (401, 403)


@pytest.mark.django_db
def test_client_cannot_set_server_controlled_schedule_fields():
    manager = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(manager)
    payload = _schedule_payload(
        id=9999, created_by=1234, created_at="2000-01-01T00:00:00Z"
    )

    response = _create_schedule_req(client, payload)

    assert response.status_code == 201
    schedule = AppointmentSchedule.objects.get(pk=response.json()["id"])
    assert schedule.pk != 9999
    assert schedule.created_by_id == manager.pk  # never the injected identity


# --- validation ---------------------------------------------------------------


@pytest.mark.django_db
def test_invalid_office_hours_rejected():
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = _create_schedule_req(
        client, _schedule_payload(start_time="09:00", end_time="08:00")
    )
    assert response.status_code == 400
    assert "end_time" in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize("duration", [0, -5])
def test_non_positive_duration_rejected(duration):
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = _create_schedule_req(
        client, _schedule_payload(slot_duration_minutes=duration)
    )
    assert response.status_code == 400
    assert "slot_duration_minutes" in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize("capacity", [0, -1])
def test_non_positive_capacity_rejected(capacity):
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = _create_schedule_req(client, _schedule_payload(default_capacity=capacity))
    assert response.status_code == 400
    assert "default_capacity" in response.json()


@pytest.mark.django_db
def test_invalid_effective_dates_rejected():
    today = timezone.localdate()
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = _create_schedule_req(
        client,
        _schedule_payload(
            effective_from=(today + timedelta(days=5)).isoformat(),
            effective_to=(today + timedelta(days=2)).isoformat(),
        ),
    )
    assert response.status_code == 400
    assert "effective_to" in response.json()


@pytest.mark.django_db
def test_empty_working_days_rejected():
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = _create_schedule_req(client, _schedule_payload(working_days=[]))
    assert response.status_code == 400
    assert "working_days" in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize("bad_day", [[7], [-1], ["Monday"]])
def test_out_of_range_working_day_rejected(bad_day):
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = _create_schedule_req(client, _schedule_payload(working_days=bad_day))
    assert response.status_code == 400
    assert "working_days" in response.json()


@pytest.mark.django_db
def test_overlapping_active_schedule_rejected():
    today = timezone.localdate()
    _bounded_schedule(
        effective_from=today, effective_to=today + timedelta(days=10), is_active=True
    )
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = _create_schedule_req(
        client,
        _schedule_payload(
            name="Second",
            effective_from=today.isoformat(),
            effective_to=(today + timedelta(days=10)).isoformat(),
        ),
    )
    assert response.status_code == 400
    assert "detail" in response.json()


@pytest.mark.django_db
def test_non_overlapping_active_schedule_allowed():
    today = timezone.localdate()
    _bounded_schedule(
        effective_from=today, effective_to=today + timedelta(days=2), is_active=True
    )
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    response = _create_schedule_req(
        client,
        _schedule_payload(
            name="Later",
            effective_from=(today + timedelta(days=3)).isoformat(),
            effective_to=(today + timedelta(days=6)).isoformat(),
        ),
    )
    assert response.status_code == 201


# --- update -------------------------------------------------------------------


@pytest.mark.django_db
def test_valid_schedule_update():
    manager = make_user_for_role(RoleCode.MANAGER)
    schedule = _bounded_schedule()
    client = authenticated_client(manager)

    response = _update_schedule_req(
        client, schedule.pk, {"name": "Renamed office", "default_capacity": 8}
    )

    assert response.status_code == 200
    schedule.refresh_from_db()
    assert schedule.name == "Renamed office"
    assert schedule.default_capacity == 8
    assert ActivityLog.objects.filter(
        action="appointment.schedule.updated", entity_id=str(schedule.pk)
    ).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code", [RoleCode.APPLICANT, RoleCode.REGISTRATION_OFFICER, RoleCode.CADASTRAL_SURVEYOR]
)
def test_non_office_role_cannot_update_schedule(code):
    schedule = _bounded_schedule()
    client = authenticated_client(make_user_for_role(code))
    response = _update_schedule_req(client, schedule.pk, {"name": "Nope"})
    assert response.status_code == 403


@pytest.mark.django_db
def test_update_conflicting_with_booked_slot_rejected():
    manager = make_user_for_role(RoleCode.MANAGER)
    schedule = _bounded_schedule()
    _slot(
        schedule,
        _tomorrow(),
        start=time(8, 0),
        end=time(8, 30),
        capacity=3,
        booked_count=1,
    )
    client = authenticated_client(manager)

    # 08:00 falls before the new 08:30 opening time.
    response = _update_schedule_req(client, schedule.pk, {"start_time": "08:30"})

    assert response.status_code == 400
    assert "detail" in response.json()
    schedule.refresh_from_db()
    assert schedule.start_time == time(8, 0)  # unchanged on rejection


@pytest.mark.django_db
def test_update_preserves_existing_booked_slot():
    manager = make_user_for_role(RoleCode.MANAGER)
    schedule = _bounded_schedule()
    slot = _slot(
        schedule,
        _tomorrow(),
        start=time(8, 0),
        end=time(8, 30),
        capacity=2,
        booked_count=2,
    )
    slot_id = slot.pk
    client = authenticated_client(manager)

    response = _update_schedule_req(
        client, schedule.pk, {"office_location": "New wing", "default_capacity": 9}
    )

    assert response.status_code == 200
    slot.refresh_from_db()
    assert slot.pk == slot_id
    assert slot.capacity == 2  # never overwritten for a booked slot
    assert slot.booked_count == 2
    assert slot.start_time == time(8, 0)


@pytest.mark.django_db
def test_deactivation_is_audited_and_keeps_slots():
    manager = make_user_for_role(RoleCode.MANAGER)
    schedule = _bounded_schedule()
    slot = _slot(schedule, _tomorrow(), booked_count=1)
    slot_id = slot.pk
    client = authenticated_client(manager)

    response = _update_schedule_req(client, schedule.pk, {"is_active": False})

    assert response.status_code == 200
    schedule.refresh_from_db()
    assert schedule.is_active is False
    assert AppointmentSlot.objects.filter(pk=slot_id).exists()
    assert ActivityLog.objects.filter(
        action="appointment.schedule.deactivated", entity_id=str(schedule.pk)
    ).exists()


# --- slot generation ----------------------------------------------------------


@pytest.mark.django_db
def test_slot_generation_creates_correct_working_day_slots():
    schedule = _bounded_schedule(working_days=[0, 1, 2, 3, 4])

    summary = appointment_workflow.generate_slots(schedule)

    slots = list(schedule.slots.all())
    assert summary["created"] == len(slots) > 0
    assert {slot.start_time for slot in slots} == {time(8, 0), time(8, 30)}
    assert {slot.end_time for slot in slots} == {time(8, 30), time(9, 0)}
    assert all(slot.date.weekday() in {0, 1, 2, 3, 4} for slot in slots)
    assert all(slot.capacity == schedule.default_capacity for slot in slots)


@pytest.mark.django_db
def test_slot_generation_is_idempotent():
    schedule = _bounded_schedule()

    first = appointment_workflow.generate_slots(schedule)
    count = schedule.slots.count()
    assert first["created"] == count > 0

    second = appointment_workflow.generate_slots(schedule)

    assert second["created"] == 0
    assert second["skipped"] == count
    assert schedule.slots.count() == count
    keys = list(schedule.slots.values_list("date", "start_time"))
    assert len(keys) == len(set(keys))


@pytest.mark.django_db
def test_slot_generation_excludes_past_slots():
    today = timezone.localdate()
    schedule = _bounded_schedule(
        effective_from=today - timedelta(days=5), effective_to=today + timedelta(days=1)
    )

    appointment_workflow.generate_slots(schedule)

    assert schedule.slots.exists()
    assert all(slot.date >= today for slot in schedule.slots.all())


@pytest.mark.django_db
def test_slot_generation_preserves_booked_capacity():
    schedule = _bounded_schedule(default_capacity=3)
    slot = _slot(
        schedule,
        _tomorrow(),
        start=time(8, 0),
        end=time(8, 30),
        capacity=2,
        booked_count=2,
    )

    appointment_workflow.generate_slots(schedule)

    slot.refresh_from_db()
    assert slot.capacity == 2
    assert slot.booked_count == 2


@pytest.mark.django_db
def test_inactive_schedule_generates_no_slots():
    schedule = _bounded_schedule(is_active=False)

    summary = appointment_workflow.generate_slots(schedule)

    assert summary["created"] == 0
    assert schedule.slots.count() == 0


@pytest.mark.django_db
def test_slot_window_is_bounded():
    schedule = _bounded_schedule(effective_to=None)

    appointment_workflow.generate_slots(schedule)

    today = timezone.localdate()
    latest = max(slot.date for slot in schedule.slots.all())
    # A 60-day window from tomorrow: the last generated day is well within it.
    assert (latest - today) <= timedelta(days=appointment_workflow.SLOT_GENERATION_WINDOW_DAYS)


# --- audit --------------------------------------------------------------------


@pytest.mark.django_db
def test_schedule_creation_writes_audit():
    manager = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(manager)

    response = _create_schedule_req(client, _schedule_payload())
    schedule_id = response.json()["id"]

    created = ActivityLog.objects.get(
        action="appointment.schedule.created", entity_id=str(schedule_id)
    )
    assert created.entity_type == "AppointmentSchedule"
    assert created.actor_id == manager.pk
    assert created.details["actor_role"] == RoleCode.MANAGER
    assert created.details["changes"]["name"] == "Front office"

    generated = ActivityLog.objects.get(
        action="appointment.schedule.slots_generated", entity_id=str(schedule_id)
    )
    assert generated.details["created"] == 6


@pytest.mark.django_db
def test_audit_failure_rolls_back_schedule_creation(monkeypatch):
    manager = make_user_for_role(RoleCode.MANAGER)
    attrs = _validated_schedule_attrs(name="Rollback office")

    def boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr(appointment_workflow, "log_activity", boom)

    with pytest.raises(RuntimeError):
        appointment_workflow.create_schedule(manager, attrs)

    assert not AppointmentSchedule.objects.filter(name="Rollback office").exists()


@pytest.mark.django_db
def test_audit_failure_rolls_back_schedule_update(monkeypatch):
    manager = make_user_for_role(RoleCode.MANAGER)
    schedule = _bounded_schedule(name="Before")

    def boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr(appointment_workflow, "log_activity", boom)

    with pytest.raises(RuntimeError):
        appointment_workflow.update_schedule(schedule, manager, {"name": "After"})

    schedule.refresh_from_db()
    assert schedule.name == "Before"


# --- concurrency --------------------------------------------------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_slot_generation_creates_no_duplicates():
    schedule = _bounded_schedule()
    schedule_id = schedule.pk
    barrier = threading.Barrier(2, timeout=15)

    def worker():
        local = AppointmentSchedule.objects.get(pk=schedule_id)
        barrier.wait()
        try:
            return appointment_workflow.generate_slots(local)["created"]
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        created = [f.result() for f in futures]

    slots = AppointmentSlot.objects.filter(schedule_id=schedule_id)
    keys = list(slots.values_list("date", "start_time"))
    assert len(keys) == len(set(keys))          # no duplicate (date, start_time)
    assert slots.count() == sum(created)        # started empty; all created once



