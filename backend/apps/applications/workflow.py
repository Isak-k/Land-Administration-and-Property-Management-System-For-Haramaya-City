"""Centralised application lifecycle rules.

Every status change goes through :func:`transition`, which validates the move
against the matrix below *and* the actor's role, then records the change in the
append-only ``ActivityLog``.

Views must never mutate ``Application.status`` directly: they call this service
so the rules (and their audit trail) stay in one place.
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.models import Application, ApplicationStatus
from apps.applications.permissions import owns_application
from apps.audit.services import log_activity

S = ApplicationStatus

# from_status -> {to_status: roles allowed to perform the move}
#
# Derived from the approved Phase 3 transition matrix. Terminal states have no
# outgoing moves.
TRANSITIONS: dict[str, dict[str, frozenset[str]]] = {
    S.DRAFT: {
        S.SUBMITTED: frozenset({RoleCode.APPLICANT, RoleCode.REGISTRATION_OFFICER}),
        S.WITHDRAWN: frozenset({RoleCode.APPLICANT, RoleCode.MANAGER}),
    },
    S.SUBMITTED: {
        S.UNDER_REVIEW: frozenset({RoleCode.REGISTRATION_OFFICER, RoleCode.MANAGER}),
        S.RETURNED_FOR_CORRECTION: frozenset({RoleCode.MANAGER}),
        S.WITHDRAWN: frozenset({RoleCode.APPLICANT, RoleCode.MANAGER}),
    },
    S.UNDER_REVIEW: {
        S.ACCEPTED: frozenset({RoleCode.MANAGER}),
        S.REJECTED: frozenset({RoleCode.MANAGER}),
        S.RETURNED_FOR_CORRECTION: frozenset({RoleCode.MANAGER}),
        S.WITHDRAWN: frozenset({RoleCode.APPLICANT, RoleCode.MANAGER}),
    },
    S.RETURNED_FOR_CORRECTION: {
        S.SUBMITTED: frozenset({RoleCode.APPLICANT, RoleCode.REGISTRATION_OFFICER}),
        S.WITHDRAWN: frozenset({RoleCode.APPLICANT, RoleCode.MANAGER}),
    },
    S.ACCEPTED: {
        S.SURVEY_REQUIRED: frozenset({RoleCode.MANAGER}),
        S.SUBMITTED_TO_CENTRAL: frozenset({RoleCode.MANAGER}),
        # An accepted application is past the applicant's withdrawal window;
        # only the office may still withdraw it.
        S.WITHDRAWN: frozenset({RoleCode.MANAGER}),
    },
    S.SURVEY_REQUIRED: {
        S.SURVEY_SUBMITTED: frozenset({RoleCode.CADASTRAL_SURVEYOR}),
        S.WITHDRAWN: frozenset({RoleCode.MANAGER}),
    },
    S.SURVEY_SUBMITTED: {
        S.SUBMITTED_TO_CENTRAL: frozenset({RoleCode.MANAGER}),
    },
    S.SUBMITTED_TO_CENTRAL: {
        S.CERTIFICATE_RECEIVED: frozenset({RoleCode.MANAGER, RoleCode.ADMINISTRATOR}),
        S.RETURNED_FOR_CORRECTION: frozenset({RoleCode.MANAGER, RoleCode.ADMINISTRATOR}),
    },
    S.CERTIFICATE_RECEIVED: {
        S.COMPLETED: frozenset({RoleCode.MANAGER}),
    },
    S.REJECTED: {},
    S.COMPLETED: {},
    S.WITHDRAWN: {},
}

# Moves that must carry a recorded reason (stored on ``decision_reason``).
REASON_REQUIRED = frozenset({S.REJECTED, S.RETURNED_FOR_CORRECTION})


class TransitionError(Exception):
    """Base class for application status-transition failures."""


class InvalidTransitionError(TransitionError):
    """The requested move is not defined by the workflow matrix."""


class TransitionForbiddenError(TransitionError):
    """The move is defined, but this actor's role may not perform it."""


def allowed_transitions(from_status: str) -> dict[str, frozenset[str]]:
    """Return the ``{to_status: allowed_roles}`` map for ``from_status``."""
    return TRANSITIONS.get(from_status, {})


@transaction.atomic
def transition(
    application: Application,
    to_status: str,
    actor,
    *,
    reason: str = "",
) -> Application:
    """Validate and apply a status change, then log it.

    The application row is re-read under a ``select_for_update`` lock so the move
    is validated against the current committed state, never against the caller's
    (possibly stale) in-memory instance. This serialises concurrent lifecycle
    changes: a concurrent withdrawal cannot be overwritten by a later transition
    (for example a survey submission) that read the row before the withdrawal.

    Lock order is ``SurveyTask`` -> ``Application`` (the survey submission path
    already holds the task lock before calling in here); no caller locks the
    application first and then waits on a task row, so the order cannot invert
    into a deadlock.

    Raises :class:`InvalidTransitionError` for an undefined move or a missing
    required reason, and :class:`TransitionForbiddenError` when the actor's role
    is not permitted to perform the move.
    """
    application = Application.objects.select_for_update().get(pk=application.pk)
    from_status = application.status
    moves = TRANSITIONS.get(from_status)

    if not moves or to_status not in moves:
        raise InvalidTransitionError(
            f"Cannot move an application from {from_status} to {to_status}."
        )

    reason = (reason or "").strip()
    if to_status in REASON_REQUIRED and not reason:
        raise InvalidTransitionError(f"A reason is required to move to {to_status}.")

    if get_role_code(actor) not in moves[to_status]:
        raise TransitionForbiddenError(
            f"Your role may not move an application from {from_status} to {to_status}."
        )

    # Defence in depth: an applicant may only drive moves on an application they
    # participate in *as an applicant*, even if a caller bypasses the
    # role-scoped queryset. Staff moves are unaffected.
    if get_role_code(actor) == RoleCode.APPLICANT and not owns_application(
        actor, application
    ):
        raise TransitionForbiddenError(
            "You may only change the status of applications you participate in."
        )

    if to_status == S.SUBMITTED:
        application.submitted_at = timezone.now()
    if reason:
        application.decision_reason = reason
    application.status = to_status
    application.save(
        update_fields=["status", "submitted_at", "decision_reason", "updated_at"]
    )

    log_activity(
        actor,
        "application_status_changed",
        "Application",
        entity_id=application.pk,
        application=application,
        details={"from": from_status, "to": to_status, "reason": reason},
    )
    return application
