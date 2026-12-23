"""Survey lifecycle API: start / submit / return / approve / cancel / history.

Exercises the Phase 3 P1c lifecycle endpoints end-to-end through the DRF test
client (session auth). Every mutation is expected to delegate to
``apps.surveying.workflow.transition``; these tests confirm the API layer
enforces the same role/ownership/reason rules, keeps survey + application +
audit changes atomic, and normalises failures into 400/403 responses.

The workflow rules themselves are covered in ``test_survey_workflow.py`` and the
read/manage surface in ``test_survey_management_api.py``.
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

_SEQ = itertools.count(1)


# --- helpers ------------------------------------------------------------------


def _owned_application(owner=None, *, status=ApplicationStatus.SURVEY_REQUIRED, requires_survey=True):
    app_type = make_application_type(
        name=f"Survey type {next(_SEQ)}",
        code=f"SURV-{next(_SEQ)}",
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


def _action(client, task, name, **payload):
    return client.post(
        reverse(f"survey-{name}", args=[task.pk]), payload, content_type="application/json"
    )


def _submitted_task(application, surveyor=None):
    """A task sitting in the SUBMITTED state, with its application advanced."""
    task = _task(application, surveyor, status=SurveyTaskStatus.SUBMITTED)
    application.status = ApplicationStatus.SURVEY_SUBMITTED
    application.save(update_fields=["status"])
    return task


# --- allowed lifecycle transitions --------------------------------------------


@pytest.mark.django_db
def test_assigned_surveyor_starts_task():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(), surveyor)

    response = _action(authenticated_client(surveyor), task, "start")

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.IN_PROGRESS


@pytest.mark.django_db
def test_submit_advances_application_and_stamps_submitted_at():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application()
    task = _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    response = _action(authenticated_client(surveyor), task, "submit")

    assert response.status_code == 200
    task.refresh_from_db()
    application.refresh_from_db()
    assert task.status == SurveyTaskStatus.SUBMITTED
    assert task.submitted_at is not None
    assert application.status == ApplicationStatus.SURVEY_SUBMITTED


@pytest.mark.django_db
def test_manager_returns_submitted_survey_with_reason():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _submitted_task(_owned_application(), surveyor)

    response = _action(authenticated_client(manager), task, "return", reason="Boundary unclear.")

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.RETURNED_FOR_CORRECTION
    assert task.review_remarks == "Boundary unclear."
    assert task.reviewed_by_id == manager.pk
    assert task.reviewed_at is not None


@pytest.mark.django_db
def test_administrator_approves_submitted_survey_with_remarks():
    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _submitted_task(_owned_application(), surveyor)

    response = _action(authenticated_client(admin), task, "approve", reason="Verified on site.")

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.APPROVED
    assert task.review_remarks == "Verified on site."
    assert task.reviewed_by_id == admin.pk


@pytest.mark.django_db
def test_approve_without_remarks_leaves_field_empty():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _submitted_task(_owned_application(), surveyor)

    response = _action(authenticated_client(manager), task, "approve")

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.APPROVED
    assert task.review_remarks == ""


@pytest.mark.django_db
def test_resubmission_clears_previous_return_remarks():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    manager = make_user_for_role(RoleCode.MANAGER)
    application = _owned_application()
    task = _task(application, surveyor, status=SurveyTaskStatus.RETURNED_FOR_CORRECTION)
    task.review_remarks = "Fix the north boundary."
    task.reviewed_by = manager
    task.save(update_fields=["review_remarks", "reviewed_by"])
    client = authenticated_client(surveyor)

    assert _action(client, task, "start").status_code == 200
    assert _action(client, task, "submit").status_code == 200

    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.SUBMITTED
    assert task.review_remarks == ""


@pytest.mark.django_db
def test_manager_cancels_assigned_and_in_progress_tasks():
    manager = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(manager)
    assigned = _task(_owned_application(), make_user_for_role(RoleCode.CADASTRAL_SURVEYOR))
    in_progress = _task(
        _owned_application(),
        make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email="b@example.com"),
        status=SurveyTaskStatus.IN_PROGRESS,
    )

    assert _action(client, assigned, "cancel", reason="Applicant withdrew.").status_code == 200
    assert _action(client, in_progress, "cancel", reason="No longer needed.").status_code == 200
    assigned.refresh_from_db()
    in_progress.refresh_from_db()
    assert assigned.status == SurveyTaskStatus.CANCELLED
    assert in_progress.status == SurveyTaskStatus.CANCELLED


# --- unauthorized roles -------------------------------------------------------


@pytest.mark.django_db
def test_only_manager_or_administrator_reviews():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    task = _submitted_task(_owned_application(), surveyor)

    assert _action(authenticated_client(officer), task, "approve").status_code == 403
    assert _action(authenticated_client(officer), task, "return", reason="x").status_code == 403
    # Not even the assigned surveyor may review their own submission.
    assert _action(authenticated_client(surveyor), task, "approve").status_code == 403


@pytest.mark.django_db
def test_manager_and_applicant_cannot_start_a_survey():
    manager = make_user_for_role(RoleCode.MANAGER)
    applicant = make_user_for_role(RoleCode.APPLICANT)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(applicant), surveyor)

    assert _action(authenticated_client(manager), task, "start").status_code == 403
    assert _action(authenticated_client(applicant), task, "start").status_code == 403


@pytest.mark.django_db
def test_foreign_surveyor_cannot_start_or_submit():
    assigned = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    foreign = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email="foreign@example.com")
    assigned_task = _task(_owned_application(), assigned, status=SurveyTaskStatus.ASSIGNED)
    in_progress_task = _task(
        _owned_application(), assigned, status=SurveyTaskStatus.IN_PROGRESS
    )

    client = authenticated_client(foreign)
    # Each move is defined and the actor holds the right role, but ownership
    # belongs to another surveyor, so the workflow forbids it.
    assert _action(client, assigned_task, "start").status_code == 403
    assert _action(client, in_progress_task, "submit").status_code == 403
    assigned_task.refresh_from_db()
    in_progress_task.refresh_from_db()
    assert assigned_task.status == SurveyTaskStatus.ASSIGNED
    assert in_progress_task.status == SurveyTaskStatus.IN_PROGRESS


@pytest.mark.django_db
def test_assigned_surveyor_cannot_approve_own_survey():
    # A manager is also the assigned surveyor of this task.
    manager = make_user_for_role(RoleCode.MANAGER)
    task = _submitted_task(_owned_application(), manager)

    response = _action(authenticated_client(manager), task, "approve")

    assert response.status_code == 403
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.SUBMITTED


@pytest.mark.django_db
def test_assigned_surveyor_cannot_return_own_survey():
    # A manager is also the assigned surveyor, so the role check passes and only
    # the self-review guard can block a return-for-correction.
    manager = make_user_for_role(RoleCode.MANAGER)
    task = _submitted_task(_owned_application(), manager)

    response = _action(authenticated_client(manager), task, "return", reason="Redo.")

    assert response.status_code == 403
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.SUBMITTED


# --- reasons, invalid and repeated transitions --------------------------------


@pytest.mark.django_db
def test_return_and_cancel_require_reason():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    submitted = _submitted_task(_owned_application(), surveyor)
    assigned = _task(_owned_application(), surveyor)
    client = authenticated_client(manager)

    assert _action(client, submitted, "return").status_code == 400
    assert _action(client, assigned, "cancel").status_code == 400
    # A blank reason is not a meaningful reason.
    assert _action(client, assigned, "cancel", reason="   ").status_code == 400
    submitted.refresh_from_db()
    assigned.refresh_from_db()
    assert submitted.status == SurveyTaskStatus.SUBMITTED
    assert assigned.status == SurveyTaskStatus.ASSIGNED


@pytest.mark.django_db
def test_invalid_and_repeated_transitions_are_rejected():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    manager = make_user_for_role(RoleCode.MANAGER)
    task = _task(_owned_application(), surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    # Starting an already in-progress task is undefined.
    assert _action(authenticated_client(surveyor), task, "start").status_code == 400

    submitted = _task(_owned_application(), surveyor, status=SurveyTaskStatus.SUBMITTED)
    assert _action(authenticated_client(surveyor), submitted, "submit").status_code == 400
    approved = _task(_owned_application(), surveyor, status=SurveyTaskStatus.APPROVED)
    assert _action(authenticated_client(manager), approved, "approve").status_code == 400


# --- terminal application -----------------------------------------------------


@pytest.mark.django_db
def test_lifecycle_blocked_on_terminal_application():
    manager = make_user_for_role(RoleCode.MANAGER)
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant, status=ApplicationStatus.WITHDRAWN)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(application, surveyor, status=SurveyTaskStatus.SUBMITTED)

    response = _action(authenticated_client(manager), task, "approve")

    assert response.status_code == 400
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.SUBMITTED


# --- application workflow coupling --------------------------------------------


@pytest.mark.django_db
def test_submit_fails_cleanly_when_application_state_forbids_advance():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    # A DRAFT application has no SURVEY_SUBMITTED move, so the coupled
    # application transition must fail and roll the survey change back.
    application = _owned_application(status=ApplicationStatus.DRAFT)
    task = _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    response = _action(authenticated_client(surveyor), task, "submit")

    assert response.status_code == 400
    assert "application" in response.json()
    task.refresh_from_db()
    application.refresh_from_db()
    assert task.status == SurveyTaskStatus.IN_PROGRESS
    assert application.status == ApplicationStatus.DRAFT


# --- atomicity ----------------------------------------------------------------


@pytest.mark.django_db
def test_audit_failure_rolls_back_lifecycle_mutation(monkeypatch):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application()
    task = _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.surveying.workflow.log_activity", _boom)
    with pytest.raises(RuntimeError):
        _action(authenticated_client(surveyor), task, "submit")

    task.refresh_from_db()
    application.refresh_from_db()
    assert task.status == SurveyTaskStatus.IN_PROGRESS
    assert task.submitted_at is None
    assert application.status == ApplicationStatus.SURVEY_REQUIRED


# --- history ------------------------------------------------------------------


@pytest.mark.django_db
def test_history_isolated_to_task_and_role_scoped():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    task = _task(application, surveyor)
    other = _task(_owned_application(), surveyor)

    # Drive a couple of events on `task` only.
    client = authenticated_client(surveyor)
    assert _action(client, task, "start").status_code == 200
    assert _action(client, task, "submit").status_code == 200
    # An unrelated task with its own history.
    _action(authenticated_client(surveyor), other, "start")

    response = authenticated_client(manager).get(reverse("survey-history", args=[task.pk]))

    assert response.status_code == 200
    rows = response.json()
    assert rows
    assert all(row["entity_type"] == "SurveyTask" for row in rows)
    assert {row["entity_id"] for row in rows} == {str(task.pk)}


@pytest.mark.django_db
def test_applicant_cannot_read_history():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(applicant), surveyor)

    response = authenticated_client(applicant).get(reverse("survey-history", args=[task.pk]))

    assert response.status_code == 403


@pytest.mark.django_db
def test_surveyor_history_is_own_tasks_only():
    assigned = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    foreign = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email="foreign@example.com")
    task = _task(_owned_application(), assigned)

    assert authenticated_client(foreign).get(reverse("survey-history", args=[task.pk])).status_code == 403


# --- /mine/ behaviour ---------------------------------------------------------


@pytest.mark.django_db
def test_mine_for_applicant_is_own_tasks_restricted_shape():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    stranger = make_user_for_role(RoleCode.APPLICANT, email="stranger@example.com")
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    own = _task(_owned_application(applicant), surveyor, instructions="internal")
    _task(_owned_application(stranger), surveyor)

    response = authenticated_client(applicant).get(reverse("survey-mine"))

    assert response.status_code == 200
    body = response.json()
    rows = body["results"] if isinstance(body, dict) else body
    assert [row["id"] for row in rows] == [own.pk]
    assert set(rows[0]) == {"id", "application_reference", "status", "status_display", "scheduled_date"}


@pytest.mark.django_db
def test_mine_for_surveyor_is_assigned_tasks_internal_shape():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    other = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email="other@example.com")
    mine = _task(_owned_application(), surveyor, instructions="do the boundary")
    _task(_owned_application(), other)

    response = authenticated_client(surveyor).get(reverse("survey-mine"))

    assert response.status_code == 200
    body = response.json()
    rows = body["results"] if isinstance(body, dict) else body
    assert [row["id"] for row in rows] == [mine.pk]
    assert rows[0]["instructions"] == "do the boundary"


@pytest.mark.django_db
def test_mine_is_forbidden_for_office_roles():
    for code in (RoleCode.MANAGER, RoleCode.ADMINISTRATOR, RoleCode.REGISTRATION_OFFICER):
        user = make_user_for_role(code, email=f"{code.lower()}@example.com")
        response = authenticated_client(user).get(reverse("survey-mine"))
        assert response.status_code == 403


# --- concurrent PATCH ---------------------------------------------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_patches_serialize_without_error():
    """Two simultaneous PATCHes on one task both succeed under the row lock.

    The per-task ``select_for_update`` serializes the updates, so neither
    request errors or corrupts state. ``serialized_rollback`` restores the
    migration-seeded roles to the shared ``--reuse-db`` database afterwards.
    """
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(), surveyor)

    barrier = threading.Barrier(2, timeout=15)
    statuses: list[int] = []

    def _do_patch(note: str) -> int:
        client = authenticated_client(manager)
        barrier.wait()
        try:
            return client.patch(
                reverse("survey-detail", args=[task.pk]),
                {"instructions": note},
                content_type="application/json",
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_do_patch, f"note-{i}") for i in range(2)]
        for future in futures:
            statuses.append(future.result(timeout=30))

    assert statuses == [200, 200]
    task.refresh_from_db()
    assert task.instructions in {"note-0", "note-1"}
