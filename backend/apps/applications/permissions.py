"""Access rules for the application management API.

Applicants only ever see their own applications; office staff see the whole
queue. All decisions are made server-side from the authenticated account and its
role — never from role, person or ownership values supplied in request data.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.models import (
    ApplicationParticipant,
    ApplicationStatus,
    ParticipantRole,
)

# Office roles: see every application.
STAFF_ROLE_CODES = (
    RoleCode.ADMINISTRATOR,
    RoleCode.MANAGER,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.CADASTRAL_SURVEYOR,
)

# Who may open a new application (online self-service or assisted walk-in).
APPLICATION_CREATE_ROLES = (
    RoleCode.APPLICANT,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.ADMINISTRATOR,
)

# Who may add/update/remove participants and representatives.
RELATIONSHIP_WRITE_ROLES = (
    RoleCode.ADMINISTRATOR,
    RoleCode.MANAGER,
    RoleCode.REGISTRATION_OFFICER,
)

# Resource updates are only permitted while the application is still a draft.
_DRAFT_ONLY_ACTIONS = frozenset({"update", "partial_update"})

# Only these participant roles establish applicant-level ownership of an
# application. Witnesses, representatives and other roles never do.
APPLICANT_OWNER_ROLES = (ParticipantRole.APPLICANT, ParticipantRole.JOINT_APPLICANT)
_APPLICANT_OWNER_ROLE_VALUES = frozenset(APPLICANT_OWNER_ROLES)

# Applications in these states are closed to participant/representative edits.
TERMINAL_STATUSES = (
    ApplicationStatus.REJECTED,
    ApplicationStatus.COMPLETED,
    ApplicationStatus.WITHDRAWN,
)
_TERMINAL_STATUS_VALUES = frozenset(TERMINAL_STATUSES)


def is_staff_role(user) -> bool:
    """True when ``user`` holds an office (non-applicant) role."""
    return get_role_code(user) in STAFF_ROLE_CODES


def owns_application(user, application) -> bool:
    """True when the user's own ``Person`` is an applicant on ``application``.

    Attendance as a witness, representative or any other role never grants
    applicant-level ownership.
    """
    person_id = getattr(user, "person_id", None)
    if person_id is None:
        return False
    return application.participants.filter(
        person_id=person_id,
        participant_role__in=_APPLICANT_OWNER_ROLE_VALUES,
    ).exists()


def can_view_application(user, application) -> bool:
    """Staff see everything; an applicant only their own applications."""
    return is_staff_role(user) or owns_application(user, application)


def is_terminal(application) -> bool:
    """True when the application is closed to participant/representative edits."""
    return application.status in _TERMINAL_STATUS_VALUES


def participant_removal_block_reason(participant) -> str | None:
    """Return a message when ``participant`` must not be removed, otherwise ``None``.

    The primary applicant and the final applicant/joint-applicant participant
    are structural: removing them would leave the application without an owner.
    """
    if participant.is_primary:
        return "The primary applicant participant cannot be removed."
    if participant.participant_role in _APPLICANT_OWNER_ROLE_VALUES:
        others = (
            ApplicationParticipant.objects.filter(
                application_id=participant.application_id,
                participant_role__in=_APPLICANT_OWNER_ROLE_VALUES,
            )
            .exclude(pk=participant.pk)
            .exists()
        )
        if not others:
            return "The last applicant participant cannot be removed."
    return None


def participant_role_change_block_reason(participant, new_role) -> str | None:
    """Return a message when changing ``participant``'s role is unsafe, otherwise ``None``.

    Guards the same structural invariants as
    :func:`participant_removal_block_reason`, so an update cannot achieve what a
    delete is forbidden to do.
    """
    if new_role is None or new_role == participant.participant_role:
        return None
    if new_role in _APPLICANT_OWNER_ROLE_VALUES:
        return None
    if participant.is_primary:
        return "The primary applicant participant must keep an applicant role."
    if participant.participant_role in _APPLICANT_OWNER_ROLE_VALUES:
        others = (
            ApplicationParticipant.objects.filter(
                application_id=participant.application_id,
                participant_role__in=_APPLICANT_OWNER_ROLE_VALUES,
            )
            .exclude(pk=participant.pk)
            .exists()
        )
        if not others:
            return "The last applicant participant must keep an applicant role."
    return None


class ApplicationPermission(BasePermission):
    """Permission rules for the top-level ``Application`` resource."""

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        action = getattr(view, "action", None)
        if action == "create":
            return get_role_code(user) in APPLICATION_CREATE_ROLES
        # Visibility is enforced by the role-scoped queryset; require a role.
        return get_role_code(user) is not None

    def has_object_permission(self, request, view, obj) -> bool:
        code = get_role_code(request.user)
        action = getattr(view, "action", None)

        if code in STAFF_ROLE_CODES:
            if action in _DRAFT_ONLY_ACTIONS:
                return obj.status == ApplicationStatus.DRAFT
            return True

        if code == RoleCode.APPLICANT:
            if not owns_application(request.user, obj):
                return False
            if action in _DRAFT_ONLY_ACTIONS:
                return obj.status == ApplicationStatus.DRAFT
            return True

        return False


class ApplicationChildPermission(BasePermission):
    """Permission rules for participants and representatives.

    Reads follow the parent application's visibility; writing is restricted to
    the office roles that maintain application records.
    """

    message = "You do not have permission to manage this application record."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and get_role_code(user) is not None)

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in SAFE_METHODS:
            return can_view_application(request.user, obj.application)
        if get_role_code(request.user) not in RELATIONSHIP_WRITE_ROLES:
            return False
        return not is_terminal(obj.application)
