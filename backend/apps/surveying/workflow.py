"""Centralised field-survey lifecycle rules.

Every ``SurveyTask`` status change goes through :func:`transition`, which
validates the requested move against the matrix below *and* the actor's role and
assigned-surveyor ownership, stamps the server-side audit fields, and records the
change in the append-only ``ActivityLog``.

Views must never mutate ``SurveyTask.status`` (or its audit fields) directly:
they call this service so the rules (and their audit trail) stay in one place.

When a survey is submitted the *application* is advanced through the existing
:mod:`apps.applications.workflow` service — never by direct assignment — so an
invalid application state is surfaced rather than silently bypassed. Returning or
approving a survey does not, by itself, move the application to
``SUBMITTED_TO_CENTRAL``; that remains a manager-controlled application action.
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications import workflow as application_workflow
from apps.applications.models import ApplicationStatus
from apps.applications.permissions import is_terminal
from apps.audit.services import log_activity
from apps.surveying.models import SurveyTask, SurveyTaskStatus

S = SurveyTaskStatus

# from_status -> {to_status: roles allowed to perform the move}. Terminal states
# (APPROVED, CANCELLED) have no outgoing moves.
TRANSITIONS: dict[str, dict[str, frozenset[str]]] = {
    S.ASSIGNED: {
        S.IN_PROGRESS: frozenset({RoleCode.CADASTRAL_SURVEYOR}),
        S.CANCELLED: frozenset({RoleCode.MANAGER, RoleCode.ADMINISTRATOR}),
    },
    S.IN_PROGRESS: {
        S.SUBMITTED: frozenset({RoleCode.CADASTRAL_SURVEYOR}),
        S.CANCELLED: frozenset({RoleCode.MANAGER, RoleCode.ADMINISTRATOR}),
    },
    S.SUBMITTED: {
        S.RETURNED_FOR_CORRECTION: frozenset(
            {RoleCode.MANAGER, RoleCode.ADMINISTRATOR}
        ),
        S.APPROVED: frozenset({RoleCode.MANAGER, RoleCode.ADMINISTRATOR}),
    },
    S.RETURNED_FOR_CORRECTION: {
        S.IN_PROGRESS: frozenset({RoleCode.CADASTRAL_SURVEYOR}),
    },
    S.APPROVED: {},
    S.CANCELLED: {},
}

# Target states that must carry a recorded reason (return / cancellation).
REASON_REQUIRED = frozenset({S.RETURNED_FOR_CORRECTION, S.CANCELLED})

# Moves into these states may only be performed by the *assigned* surveyor.
_SURVEYOR_OWNED_TARGETS = frozenset({S.IN_PROGRESS, S.SUBMITTED})

# States in which a task may still be reassigned to another surveyor, i.e. before
# it has been submitted for review (assigned or in progress).
_REASSIGNABLE_STATUSES = frozenset({S.ASSIGNED, S.IN_PROGRESS})


class SurveyTransitionError(Exception):
    """Base class for survey status-transition failures."""


class InvalidSurveyTransitionError(SurveyTransitionError):
    """The requested move is not defined by the workflow matrix (or its rules)."""


class SurveyTransitionForbiddenError(SurveyTransitionError):
    """The move is defined, but this actor may not perform it."""


def allowed_transitions(from_status: str) -> dict[str, frozenset[str]]:
    """Return the ``{to_status: allowed_roles}`` map for ``from_status``."""
    return TRANSITIONS.get(from_status, {})


def application_requires_survey(application) -> bool:
    """True when the application's type is flagged as requiring a field survey."""
    return bool(getattr(application.application_type, "requires_survey", False))


def ensure_survey_requestable(application) -> None:
    """Guard a new survey task against a closed or non-survey application.

    Raises :class:`InvalidSurveyTransitionError` when the application does not
    require a survey or is already in a terminal state. Centralised here so the
    API layer does not re-implement the rule.
    """
    if is_terminal(application):
        raise InvalidSurveyTransitionError(
            "A survey cannot be created for a closed application."
        )
    if not application_requires_survey(application):
        raise InvalidSurveyTransitionError(
            "This application type does not require a survey."
        )


def reassignment_allowed(task: SurveyTask) -> bool:
    """True when ``task`` may still be reassigned to another surveyor."""
    return task.status in _REASSIGNABLE_STATUSES


@transaction.atomic
def transition(
    task: SurveyTask,
    to_status: str,
    actor,
    *,
    reason: str = "",
) -> SurveyTask:
    """Validate and apply a survey status change, then log it.

    The task row is locked for the duration so concurrent lifecycle actions are
    serialised. ``submitted_at`` is stamped on submission; ``reviewed_by`` and
    ``reviewed_at`` are stamped on review (return / approve) — always from the
    server, never from client-supplied values.

    Raises :class:`InvalidSurveyTransitionError` for an undefined move, a missing
    required reason, or an operation on a terminal state/application, and
    :class:`SurveyTransitionForbiddenError` when the actor's role or assigned
    ownership does not permit the move. Submitting the survey advances the
    application through :mod:`apps.applications.workflow`; any failure there (or
    in audit logging) rolls the whole operation back.
    """
    task = SurveyTask.objects.select_for_update().get(pk=task.pk)
    from_status = task.status
    moves = TRANSITIONS.get(from_status)

    if not moves or to_status not in moves:
        raise InvalidSurveyTransitionError(
            f"Cannot move a survey from {from_status} to {to_status}."
        )

    reason = (reason or "").strip()
    if to_status in REASON_REQUIRED and not reason:
        raise InvalidSurveyTransitionError(
            f"A reason is required to move a survey to {to_status}."
        )

    if get_role_code(actor) not in moves[to_status]:
        raise SurveyTransitionForbiddenError(
            f"Your role may not move a survey from {from_status} to {to_status}."
        )

    application = task.application
    if is_terminal(application):
        raise InvalidSurveyTransitionError(
            "The application is closed; its survey can no longer be changed."
        )

    actor_pk = getattr(actor, "pk", None)
    if to_status in _SURVEYOR_OWNED_TARGETS and task.assigned_surveyor_id != actor_pk:
        raise SurveyTransitionForbiddenError(
            "Only the assigned surveyor may perform this action."
        )
    if (
        to_status in {S.RETURNED_FOR_CORRECTION, S.APPROVED}
        and task.assigned_surveyor_id == actor_pk
    ):
        raise SurveyTransitionForbiddenError(
            "A surveyor may not review their own survey."
        )

    now = timezone.now()
    if to_status == S.SUBMITTED:
        # A fresh submission is un-reviewed again.
        task.submitted_at = now
        task.reviewed_by = None
        task.reviewed_at = None
        task.review_remarks = ""
    elif to_status in {S.RETURNED_FOR_CORRECTION, S.APPROVED}:
        task.reviewed_by = actor
        task.reviewed_at = now
        task.review_remarks = reason

    task.status = to_status
    task.save(
        update_fields=[
            "status",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "review_remarks",
            "updated_at",
        ]
    )

    if to_status == S.SUBMITTED:
        application_workflow.transition(
            application, ApplicationStatus.SURVEY_SUBMITTED, actor
        )

    log_activity(
        actor,
        "survey_status_changed",
        "SurveyTask",
        entity_id=task.pk,
        application=application,
        details={"from": from_status, "to": to_status, "reason": reason},
    )
    return task
