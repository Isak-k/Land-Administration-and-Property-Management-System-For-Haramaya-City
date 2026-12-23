"""Survey management API: read visibility and office management.

Exercises the Phase 3 P1b survey endpoints end-to-end through the DRF test
client (session auth): role-scoped list/retrieve, applicant field restrictions,
surveyor assignment scoping, manager/administrator creation and update,
read-only registration-officer access, validation of the application and the
assignee, single-active-task enforcement (including the concurrent case),
pre-submission edit/reassignment gating, ignored protected fields and atomic
audit logging.

Lifecycle transitions are covered separately in ``test_survey_workflow.py``.
"""

import itertools
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connections
from django.urls import reverse

from apps.accounts.roles import RoleCode
from apps.applications.models import (
    ApplicationParticipant,
    ApplicationStatus,
    ParticipantRole,
)
from apps.audit.models import ActivityLog
from apps.surveying.models import SurveyTask, SurveyTaskStatus
from tests.helpers import (
    authenticated_client,
    make_application,
    make_application_type,
    make_user_for_role,
)

_APP_TYPE_SEQ = itertools.count(1)


# --- helpers ------------------------------------------------------------------


def _owned_application(owner, *, status=ApplicationStatus.SURVEY_REQUIRED, requires_survey=True):
    app_type = make_application_type(
        name=f"Survey type {next(_APP_TYPE_SEQ)}",
        code=f"SURV-{next(_APP_TYPE_SEQ)}",
        requires_survey=requires_survey,
    )
    application = make_application(application_type=app_type, status=status)
    if owner is not None:
        ApplicationParticipant.objects.create(
            application=application,
            person=owner.person,
            participant_role=ParticipantRole.APPLICANT,
            is_primary=True,
        )
    return application


def _task(application, surveyor=None, *, status=SurveyTaskStatus.ASSIGNED, **kwargs):
    return SurveyTask.objects.create(
        application=application,
        assigned_surveyor=surveyor,
        status=status,
        **kwargs,
    )


def _rows(response):
    body = response.json()
    if isinstance(body, dict) and "results" in body:
        return body["results"]
    return body


def _create(client, application, **extra):
    payload = {"application": application.pk}
    payload.update(extra)
    return client.post(reverse("survey-list"), payload, content_type="application/json")


def _patch(client, task, **payload):
    return client.patch(
        reverse("survey-detail", args=[task.pk]), payload, content_type="application/json"
    )


# --- role-based list / retrieve -----------------------------------------------


@pytest.mark.django_db
def test_manager_sees_all_tasks():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    _task(_owned_application(None), surveyor)
    _task(_owned_application(None), surveyor)

    response = authenticated_client(manager).get(reverse("survey-list"))

    assert response.status_code == 200
    assert len(_rows(response)) == 2


@pytest.mark.django_db
def test_registration_officer_sees_all_tasks_but_cannot_manage():
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application(None)
    _task(application, surveyor)

    client = authenticated_client(officer)
    assert client.get(reverse("survey-list")).status_code == 200
    assert len(_rows(client.get(reverse("survey-list")))) == 1

    # Read-only: cannot create or update.
    assert _create(client, application).status_code == 403
    task = SurveyTask.objects.first()
    assert _patch(client, task, instructions="x").status_code == 403


@pytest.mark.django_db
def test_surveyor_sees_only_assigned_tasks():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    other = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email="other@example.com")
    mine = _task(_owned_application(None), surveyor)
    _task(_owned_application(None), other)

    client = authenticated_client(surveyor)
    response = client.get(reverse("survey-list"))

    assert response.status_code == 200
    rows = _rows(response)
    assert [row["id"] for row in rows] == [mine.pk]

    # The other surveyor's task is hidden entirely (404, not 403).
    assert (
        client.get(reverse("survey-detail", args=[SurveyTask.objects.exclude(pk=mine.pk).get().pk])).status_code
        == 404
    )


@pytest.mark.django_db
def test_applicant_sees_only_own_application_tasks():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    stranger = make_user_for_role(RoleCode.APPLICANT, email="stranger@example.com")
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)

    own = _task(_owned_application(applicant), surveyor)
    foreign = _task(_owned_application(stranger), surveyor)

    client = authenticated_client(applicant)
    response = client.get(reverse("survey-list"))

    assert response.status_code == 200
    rows = _rows(response)
    assert [row["id"] for row in rows] == [own.pk]
    assert client.get(reverse("survey-detail", args=[foreign.pk])).status_code == 404


@pytest.mark.django_db
def test_applicant_response_exposes_only_safe_fields():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(
        _owned_application(applicant),
        surveyor,
        instructions="Internal GIS note",
        review_remarks="Reviewer only",
    )

    response = authenticated_client(applicant).get(
        reverse("survey-detail", args=[task.pk])
    )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"id", "application_reference", "status", "status_display", "scheduled_date"}
    for leaked in ("instructions", "review_remarks", "reviewed_by", "submitted_at", "assigned_surveyor"):
        assert leaked not in body


@pytest.mark.django_db
def test_staff_representation_includes_internal_fields():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor, instructions="Internal GIS note")

    body = authenticated_client(manager).get(
        reverse("survey-detail", args=[task.pk])
    ).json()

    assert body["instructions"] == "Internal GIS note"
    assert body["assigned_surveyor"] == surveyor.pk


# --- filters ------------------------------------------------------------------


@pytest.mark.django_db
def test_list_filters_by_application_status_and_surveyor():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    other = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email="other@example.com")
    app_a = _owned_application(None)
    app_b = _owned_application(None)
    task_a = _task(app_a, surveyor, status=SurveyTaskStatus.IN_PROGRESS)
    _task(app_b, other)

    client = authenticated_client(manager)
    assert [r["id"] for r in _rows(client.get(reverse("survey-list"), {"application": app_a.pk}))] == [task_a.pk]
    assert [r["id"] for r in _rows(client.get(reverse("survey-list"), {"status": "IN_PROGRESS"}))] == [task_a.pk]
    assert [r["id"] for r in _rows(client.get(reverse("survey-list"), {"assigned_surveyor": surveyor.pk}))] == [task_a.pk]


# --- creation -----------------------------------------------------------------


@pytest.mark.django_db
def test_manager_creates_task_with_assignment():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application(None)

    response = _create(
        authenticated_client(manager),
        application,
        assigned_surveyor=surveyor.pk,
        scheduled_date="2026-01-15",
        instructions="Survey the north boundary.",
    )

    assert response.status_code == 201
    task = SurveyTask.objects.get(application=application)
    assert task.assigned_surveyor_id == surveyor.pk
    assert task.status == SurveyTaskStatus.ASSIGNED
    assert str(task.scheduled_date) == "2026-01-15"


@pytest.mark.django_db
def test_create_rejects_non_survey_application():
    manager = make_user_for_role(RoleCode.MANAGER)
    application = _owned_application(None, requires_survey=False)

    response = _create(authenticated_client(manager), application)

    assert response.status_code == 400
    assert "application" in response.json()


@pytest.mark.django_db
def test_create_rejects_terminal_application():
    manager = make_user_for_role(RoleCode.MANAGER)
    application = _owned_application(None, status=ApplicationStatus.WITHDRAWN)

    response = _create(authenticated_client(manager), application)

    assert response.status_code == 400
    assert not SurveyTask.objects.filter(application=application).exists()


@pytest.mark.django_db
def test_create_rejects_assignee_without_surveyor_role():
    manager = make_user_for_role(RoleCode.MANAGER)
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    application = _owned_application(None)

    response = _create(
        authenticated_client(manager), application, assigned_surveyor=officer.pk
    )

    assert response.status_code == 400
    assert "assigned_surveyor" in response.json()


@pytest.mark.django_db
def test_create_rejects_second_active_task():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application(None)
    _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    response = _create(authenticated_client(manager), application)

    assert response.status_code == 400
    assert SurveyTask.objects.filter(application=application).count() == 1


@pytest.mark.django_db
def test_create_allows_new_task_after_previous_is_terminal():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application(None)
    _task(application, surveyor, status=SurveyTaskStatus.CANCELLED)

    response = _create(authenticated_client(manager), application)

    assert response.status_code == 201


@pytest.mark.django_db
def test_surveyor_and_applicant_cannot_create():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    applicant = make_user_for_role(RoleCode.APPLICANT)

    assert _create(authenticated_client(surveyor), _owned_application(None)).status_code == 403
    assert _create(authenticated_client(applicant), _owned_application(applicant)).status_code == 403


# --- update -------------------------------------------------------------------


@pytest.mark.django_db
def test_manager_updates_schedule_and_instructions():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    response = _patch(
        authenticated_client(manager),
        task,
        scheduled_date="2026-02-01",
        instructions="Updated note.",
    )

    assert response.status_code == 200
    task.refresh_from_db()
    assert str(task.scheduled_date) == "2026-02-01"
    assert task.instructions == "Updated note."


@pytest.mark.django_db
def test_manager_reassigns_before_submission():
    manager = make_user_for_role(RoleCode.MANAGER)
    first = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email="first@example.com")
    second = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email="second@example.com")
    task = _task(_owned_application(None), first, status=SurveyTaskStatus.IN_PROGRESS)

    response = _patch(authenticated_client(manager), task, assigned_surveyor=second.pk)

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.assigned_surveyor_id == second.pk


@pytest.mark.django_db
def test_reassign_rejects_non_surveyor():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    task = _task(_owned_application(None), surveyor)

    response = _patch(authenticated_client(manager), task, assigned_surveyor=officer.pk)

    assert response.status_code == 400
    assert "assigned_surveyor" in response.json()


@pytest.mark.django_db
def test_update_blocked_after_submission():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None, status=ApplicationStatus.SURVEY_SUBMITTED), surveyor, status=SurveyTaskStatus.SUBMITTED)

    response = _patch(authenticated_client(manager), task, instructions="too late")

    assert response.status_code == 400
    task.refresh_from_db()
    assert task.instructions == ""


@pytest.mark.django_db
def test_update_blocked_on_terminal_application():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None, status=ApplicationStatus.WITHDRAWN), surveyor)

    response = _patch(authenticated_client(manager), task, instructions="x")

    assert response.status_code == 400


@pytest.mark.django_db
def test_protected_fields_in_patch_are_ignored():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    other = make_user_for_role(RoleCode.MANAGER, email="other.manager@example.com")
    task = _task(_owned_application(None), surveyor)

    response = _patch(
        authenticated_client(manager),
        task,
        status=SurveyTaskStatus.APPROVED,
        submitted_at="2020-01-01T00:00:00Z",
        reviewed_by=other.pk,
        reviewed_at="2020-01-01T00:00:00Z",
        instructions="ok",
    )

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.ASSIGNED
    assert task.submitted_at is None
    assert task.reviewed_by_id is None
    assert task.reviewed_at is None
    assert task.instructions == "ok"


@pytest.mark.django_db
def test_surveyor_cannot_update_own_task():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    response = _patch(authenticated_client(surveyor), task, instructions="x")

    assert response.status_code == 403


# --- mine ---------------------------------------------------------------------


@pytest.mark.django_db
def test_mine_returns_only_callers_own_tasks():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    stranger = make_user_for_role(RoleCode.APPLICANT, email="stranger@example.com")
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    own = _task(_owned_application(applicant), surveyor)
    _task(_owned_application(stranger), surveyor)

    response = authenticated_client(applicant).get(reverse("survey-mine"))

    assert response.status_code == 200
    rows = _rows(response)
    assert [row["id"] for row in rows] == [own.pk]
    assert set(rows[0]) == {"id", "application_reference", "status", "status_display", "scheduled_date"}


# --- audit logging and rollback -----------------------------------------------


@pytest.mark.django_db
def test_create_writes_activity_log():
    manager = make_user_for_role(RoleCode.MANAGER)
    application = _owned_application(None)

    response = _create(authenticated_client(manager), application)

    assert response.status_code == 201
    task = SurveyTask.objects.get(application=application)
    assert ActivityLog.objects.filter(
        action="survey_task_created", entity_id=str(task.pk)
    ).exists()


@pytest.mark.django_db
def test_update_writes_activity_log():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    assert _patch(authenticated_client(manager), task, instructions="x").status_code == 200
    assert ActivityLog.objects.filter(
        action="survey_task_updated", entity_id=str(task.pk)
    ).exists()


@pytest.mark.django_db
def test_create_rolls_back_when_audit_logging_fails(monkeypatch):
    manager = make_user_for_role(RoleCode.MANAGER)
    application = _owned_application(None)

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.surveying.views.log_activity", _boom)
    with pytest.raises(RuntimeError):
        _create(authenticated_client(manager), application)

    assert not SurveyTask.objects.filter(application=application).exists()


# --- concurrency --------------------------------------------------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_creates_for_same_application_allow_only_one():
    """Two simultaneous creates for one application must not both land.

    Uses a real (non-wrapped) transaction and a barrier so both requests enter
    the view together. The per-application ``select_for_update`` lock
    serializes them, so the single-active-task check sees the first row and the
    second request is rejected — exactly one task survives.

    ``serialized_rollback=True`` restores the post-migration snapshot after the
    test so migration-seeded reference data (the system roles) is not lost from
    the shared ``--reuse-db`` database.
    """
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application(None)

    barrier = threading.Barrier(2, timeout=15)
    statuses: list[int] = []

    def _do_create() -> int:
        client = authenticated_client(manager)
        barrier.wait()
        try:
            return _create(client, application, assigned_surveyor=surveyor.pk).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_do_create) for _ in range(2)]
        for future in futures:
            statuses.append(future.result(timeout=30))

    assert sorted(statuses) == [201, 400]
    assert SurveyTask.objects.filter(application=application).count() == 1
