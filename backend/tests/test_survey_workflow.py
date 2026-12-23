"""Survey workflow core: transitions, roles, ownership and application coupling.

Exercises :mod:`apps.surveying.workflow` directly (there is no API layer yet),
covering every allowed and forbidden transition, role and assigned-surveyor
ownership, the reviewer-cannot-review-own-work rule (approve and return),
reason requirements, terminal-state protection, the application-workflow
coupling on submission (including the concurrent submit-vs-withdrawal race),
and atomic rollback when the application transition or audit logging fails.
"""

import itertools
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connections

from apps.accounts.roles import RoleCode
from apps.applications import workflow as application_workflow
from apps.applications.models import ApplicationStatus
from apps.applications.workflow import InvalidTransitionError as ApplicationTransitionError
from apps.audit.models import ActivityLog
from apps.surveying.models import SurveyTask, SurveyTaskStatus
from apps.surveying.workflow import (
    InvalidSurveyTransitionError,
    SurveyTransitionForbiddenError,
    application_requires_survey,
    ensure_survey_requestable,
    reassignment_allowed,
    transition,
)
from tests.helpers import make_application, make_application_type, make_user_for_role

# --- builders -----------------------------------------------------------------

_APP_TYPE_SEQ = itertools.count(1)


def _app(status=ApplicationStatus.SURVEY_REQUIRED, *, requires_survey=True):
    n = next(_APP_TYPE_SEQ)
    app_type = make_application_type(
        name=f"Survey type {n}", code=f"SURV-{n}", requires_survey=requires_survey
    )
    return make_application(application_type=app_type, status=status)


def _task(application, surveyor=None, *, status=SurveyTaskStatus.ASSIGNED):
    return SurveyTask.objects.create(
        application=application,
        assigned_surveyor=surveyor,
        status=status,
    )


def _surveyor(email="surveyor.one@example.com"):
    return make_user_for_role(RoleCode.CADASTRAL_SURVEYOR, email=email)


def _manager(email="manager.one@example.com"):
    return make_user_for_role(RoleCode.MANAGER, email=email)


def _admin(email="admin.one@example.com"):
    return make_user_for_role(RoleCode.ADMINISTRATOR, email=email)


# --- allowed transitions ------------------------------------------------------


@pytest.mark.django_db
def test_assigned_to_in_progress_by_assigned_surveyor():
    surveyor = _surveyor()
    task = _task(_app(), surveyor)

    result = transition(task, SurveyTaskStatus.IN_PROGRESS, surveyor)

    assert result.status == SurveyTaskStatus.IN_PROGRESS
    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.IN_PROGRESS


@pytest.mark.django_db
def test_in_progress_to_submitted_stamps_and_advances_application():
    surveyor = _surveyor()
    application = _app()
    task = _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    result = transition(task, SurveyTaskStatus.SUBMITTED, surveyor)

    assert result.status == SurveyTaskStatus.SUBMITTED
    assert result.submitted_at is not None
    application.refresh_from_db()
    assert application.status == ApplicationStatus.SURVEY_SUBMITTED


@pytest.mark.django_db
def test_submitted_to_returned_records_review_and_reason():
    manager = _manager()
    task = _task(_app(), _surveyor(), status=SurveyTaskStatus.SUBMITTED)

    result = transition(
        task, SurveyTaskStatus.RETURNED_FOR_CORRECTION, manager, reason="Redo the boundary."
    )

    assert result.status == SurveyTaskStatus.RETURNED_FOR_CORRECTION
    assert result.reviewed_by_id == manager.pk
    assert result.reviewed_at is not None
    assert result.review_remarks == "Redo the boundary."


@pytest.mark.django_db
def test_submitted_to_approved_records_review():
    manager = _manager()
    task = _task(_app(), _surveyor(), status=SurveyTaskStatus.SUBMITTED)

    result = transition(task, SurveyTaskStatus.APPROVED, manager)

    assert result.status == SurveyTaskStatus.APPROVED
    assert result.reviewed_by_id == manager.pk
    assert result.reviewed_at is not None


@pytest.mark.django_db
def test_returned_to_in_progress_by_assigned_surveyor():
    surveyor = _surveyor()
    task = _task(_app(), surveyor, status=SurveyTaskStatus.RETURNED_FOR_CORRECTION)

    result = transition(task, SurveyTaskStatus.IN_PROGRESS, surveyor)

    assert result.status == SurveyTaskStatus.IN_PROGRESS


@pytest.mark.django_db
def test_assigned_to_cancelled_by_manager():
    manager = _manager()
    task = _task(_app(), _surveyor())

    result = transition(task, SurveyTaskStatus.CANCELLED, manager, reason="Duplicate request.")

    assert result.status == SurveyTaskStatus.CANCELLED


@pytest.mark.django_db
def test_in_progress_to_cancelled_by_administrator():
    admin = _admin()
    task = _task(_app(), _surveyor(), status=SurveyTaskStatus.IN_PROGRESS)

    result = transition(task, SurveyTaskStatus.CANCELLED, admin, reason="Withdrawn by owner.")

    assert result.status == SurveyTaskStatus.CANCELLED


@pytest.mark.django_db
def test_transition_writes_activity_log():
    surveyor = _surveyor()
    task = _task(_app(), surveyor)

    transition(task, SurveyTaskStatus.IN_PROGRESS, surveyor)

    assert ActivityLog.objects.filter(
        action="survey_status_changed", entity_id=str(task.pk)
    ).exists()


# --- forbidden transitions ----------------------------------------------------


@pytest.mark.django_db
def test_undefined_transition_is_rejected():
    surveyor = _surveyor()
    task = _task(_app(), surveyor, status=SurveyTaskStatus.ASSIGNED)

    # ASSIGNED -> SUBMITTED skips IN_PROGRESS and is not in the matrix.
    with pytest.raises(InvalidSurveyTransitionError):
        transition(task, SurveyTaskStatus.SUBMITTED, surveyor)

    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.ASSIGNED


@pytest.mark.django_db
@pytest.mark.parametrize(
    "status", [SurveyTaskStatus.APPROVED, SurveyTaskStatus.CANCELLED]
)
def test_terminal_states_have_no_outgoing_transitions(status):
    manager = _manager()
    task = _task(_app(), _surveyor(), status=status)

    with pytest.raises(InvalidSurveyTransitionError):
        transition(task, SurveyTaskStatus.IN_PROGRESS, manager)


@pytest.mark.django_db
def test_repeat_transition_is_rejected():
    manager = _manager()
    task = _task(_app(), _surveyor(), status=SurveyTaskStatus.SUBMITTED)

    transition(task, SurveyTaskStatus.APPROVED, manager)

    # A second approval must not be accepted.
    with pytest.raises(InvalidSurveyTransitionError):
        transition(task, SurveyTaskStatus.APPROVED, manager)


# --- unauthorized roles -------------------------------------------------------


@pytest.mark.django_db
def test_manager_cannot_start_survey():
    manager = _manager()
    task = _task(_app(), _surveyor())

    with pytest.raises(SurveyTransitionForbiddenError):
        transition(task, SurveyTaskStatus.IN_PROGRESS, manager)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [RoleCode.REGISTRATION_OFFICER, RoleCode.APPLICANT, RoleCode.CADASTRAL_SURVEYOR],
)
def test_only_manager_or_administrator_may_approve(code):
    actor = make_user_for_role(code, email=f"{code.lower()}.approve@example.com")
    task = _task(_app(), _surveyor(), status=SurveyTaskStatus.SUBMITTED)

    with pytest.raises(SurveyTransitionForbiddenError):
        transition(task, SurveyTaskStatus.APPROVED, actor)


# --- assigned-surveyor ownership ----------------------------------------------


@pytest.mark.django_db
def test_other_surveyor_cannot_start_task():
    owner = _surveyor("owner@example.com")
    other = _surveyor("other@example.com")
    task = _task(_app(), owner)

    with pytest.raises(SurveyTransitionForbiddenError):
        transition(task, SurveyTaskStatus.IN_PROGRESS, other)


@pytest.mark.django_db
def test_other_surveyor_cannot_submit_task():
    owner = _surveyor("owner2@example.com")
    other = _surveyor("other2@example.com")
    task = _task(_app(), owner, status=SurveyTaskStatus.IN_PROGRESS)

    with pytest.raises(SurveyTransitionForbiddenError):
        transition(task, SurveyTaskStatus.SUBMITTED, other)

    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.IN_PROGRESS


@pytest.mark.django_db
def test_task_without_assigned_surveyor_cannot_be_started():
    surveyor = _surveyor()
    task = _task(_app(), None)

    with pytest.raises(SurveyTransitionForbiddenError):
        transition(task, SurveyTaskStatus.IN_PROGRESS, surveyor)


# --- reviewer cannot approve own work -----------------------------------------


@pytest.mark.django_db
def test_assigned_surveyor_cannot_approve_own_survey():
    # The same account is both the assignee and a review-eligible role, so the
    # role check passes and only the self-approval guard can stop it.
    manager = _manager()
    task = _task(_app(), manager, status=SurveyTaskStatus.SUBMITTED)

    with pytest.raises(SurveyTransitionForbiddenError):
        transition(task, SurveyTaskStatus.APPROVED, manager)

    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.SUBMITTED


@pytest.mark.django_db
def test_assigned_surveyor_cannot_return_own_survey():
    # The same account is both the assignee and a review-eligible role, so the
    # role check passes and only the self-review guard can stop a
    # return-for-correction authored by the surveyor who submitted the task.
    manager = _manager()
    task = _task(_app(), manager, status=SurveyTaskStatus.SUBMITTED)

    with pytest.raises(SurveyTransitionForbiddenError):
        transition(
            task, SurveyTaskStatus.RETURNED_FOR_CORRECTION, manager, reason="Redo."
        )

    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.SUBMITTED


# --- reason requirements ------------------------------------------------------


@pytest.mark.django_db
def test_return_requires_meaningful_reason():
    manager = _manager()
    task = _task(_app(), _surveyor(), status=SurveyTaskStatus.SUBMITTED)

    with pytest.raises(InvalidSurveyTransitionError):
        transition(task, SurveyTaskStatus.RETURNED_FOR_CORRECTION, manager)
    with pytest.raises(InvalidSurveyTransitionError):
        transition(task, SurveyTaskStatus.RETURNED_FOR_CORRECTION, manager, reason="   ")


@pytest.mark.django_db
def test_cancel_requires_meaningful_reason():
    manager = _manager()
    task = _task(_app(), _surveyor())

    with pytest.raises(InvalidSurveyTransitionError):
        transition(task, SurveyTaskStatus.CANCELLED, manager)
    with pytest.raises(InvalidSurveyTransitionError):
        transition(task, SurveyTaskStatus.CANCELLED, manager, reason="  ")


# --- terminal application protection ------------------------------------------


@pytest.mark.django_db
def test_mutation_on_closed_application_is_rejected():
    surveyor = _surveyor()
    application = _app(status=ApplicationStatus.WITHDRAWN)
    task = _task(application, surveyor)

    with pytest.raises(InvalidSurveyTransitionError):
        transition(task, SurveyTaskStatus.IN_PROGRESS, surveyor)

    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.ASSIGNED


# --- application workflow integration -----------------------------------------


@pytest.mark.django_db
def test_submit_rolls_back_when_application_not_survey_required():
    surveyor = _surveyor()
    application = _app(status=ApplicationStatus.ACCEPTED)
    task = _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    # The application is not in SURVEY_REQUIRED, so the coupled application
    # transition fails and must roll the survey submission back too.
    with pytest.raises(ApplicationTransitionError):
        transition(task, SurveyTaskStatus.SUBMITTED, surveyor)

    task.refresh_from_db()
    application.refresh_from_db()
    assert task.status == SurveyTaskStatus.IN_PROGRESS
    assert task.submitted_at is None
    assert application.status == ApplicationStatus.ACCEPTED


@pytest.mark.django_db
def test_approving_survey_does_not_advance_application():
    manager = _manager()
    application = _app(status=ApplicationStatus.SURVEY_SUBMITTED)
    task = _task(application, _surveyor(), status=SurveyTaskStatus.SUBMITTED)

    transition(task, SurveyTaskStatus.APPROVED, manager)

    application.refresh_from_db()
    assert application.status == ApplicationStatus.SURVEY_SUBMITTED


# --- atomic rollback ----------------------------------------------------------


@pytest.mark.django_db
def test_audit_failure_rolls_back_survey_mutation(monkeypatch):
    surveyor = _surveyor()
    task = _task(_app(), surveyor)

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.surveying.workflow.log_activity", _boom)
    with pytest.raises(RuntimeError):
        transition(task, SurveyTaskStatus.IN_PROGRESS, surveyor)

    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.ASSIGNED


@pytest.mark.django_db
def test_audit_failure_on_submit_also_rolls_back_application(monkeypatch):
    surveyor = _surveyor()
    application = _app()
    task = _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.surveying.workflow.log_activity", _boom)
    with pytest.raises(RuntimeError):
        transition(task, SurveyTaskStatus.SUBMITTED, surveyor)

    task.refresh_from_db()
    application.refresh_from_db()
    assert task.status == SurveyTaskStatus.IN_PROGRESS
    assert application.status == ApplicationStatus.SURVEY_REQUIRED


# --- centralised rule helpers -------------------------------------------------


@pytest.mark.django_db
def test_application_requires_survey_reflects_type_flag():
    assert application_requires_survey(_app(requires_survey=True)) is True
    assert application_requires_survey(_app(requires_survey=False)) is False


@pytest.mark.django_db
def test_ensure_survey_requestable_accepts_survey_type():
    ensure_survey_requestable(_app(requires_survey=True))


@pytest.mark.django_db
def test_ensure_survey_requestable_rejects_non_survey_type():
    with pytest.raises(InvalidSurveyTransitionError):
        ensure_survey_requestable(_app(requires_survey=False))


@pytest.mark.django_db
def test_ensure_survey_requestable_rejects_closed_application():
    with pytest.raises(InvalidSurveyTransitionError):
        ensure_survey_requestable(_app(status=ApplicationStatus.WITHDRAWN))


@pytest.mark.django_db
def test_reassignment_allowed_only_before_submission():
    surveyor = _surveyor()
    application = _app()

    assert reassignment_allowed(_task(application, surveyor)) is True
    assert (
        reassignment_allowed(
            _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)
        )
        is True
    )
    assert (
        reassignment_allowed(
            _task(application, surveyor, status=SurveyTaskStatus.SUBMITTED)
        )
        is False
    )
    assert (
        reassignment_allowed(
            _task(application, surveyor, status=SurveyTaskStatus.APPROVED)
        )
        is False
    )


# --- concurrent submission vs withdrawal --------------------------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_submit_and_withdraw_cannot_resurrect_terminal_application():
    """A survey submission racing an application withdrawal stays consistent.

    The application transition re-reads ``Application`` under
    ``select_for_update``, so whichever writer loses the race is validated
    against the committed state. A terminal (``WITHDRAWN``) application can
    therefore never be advanced to ``SURVEY_SUBMITTED`` by a submission that read
    the row beforehand. ``serialized_rollback`` restores the migration-seeded
    roles to the shared ``--reuse-db`` database afterwards.
    """
    surveyor = _surveyor("race-surveyor@example.com")
    manager = _manager("race-manager@example.com")
    application = _app(status=ApplicationStatus.SURVEY_REQUIRED)
    task = _task(application, surveyor, status=SurveyTaskStatus.IN_PROGRESS)

    barrier = threading.Barrier(2, timeout=15)
    outcomes: list[str] = []

    def _submit() -> str:
        barrier.wait()
        try:
            transition(task, SurveyTaskStatus.SUBMITTED, surveyor)
            return "submitted"
        except (InvalidSurveyTransitionError, ApplicationTransitionError):
            return "submit_rejected"
        finally:
            connections.close_all()

    def _withdraw() -> str:
        barrier.wait()
        try:
            application_workflow.transition(
                application, ApplicationStatus.WITHDRAWN, manager
            )
            return "withdrawn"
        except ApplicationTransitionError:
            return "withdraw_rejected"
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_submit), pool.submit(_withdraw)]
        for future in futures:
            outcomes.append(future.result(timeout=30))

    application.refresh_from_db()
    task.refresh_from_db()

    # Exactly one writer wins and the two states stay consistent.
    assert outcomes.count("submitted") + outcomes.count("withdrawn") == 1
    assert application.status in {
        ApplicationStatus.WITHDRAWN,
        ApplicationStatus.SURVEY_SUBMITTED,
    }
    if application.status == ApplicationStatus.WITHDRAWN:
        # The terminal state stands; the survey was not advanced onto it.
        assert task.status == SurveyTaskStatus.IN_PROGRESS
    else:
        assert task.status == SurveyTaskStatus.SUBMITTED
