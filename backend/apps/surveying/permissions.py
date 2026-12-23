"""Access rules for the survey management API.

Visibility is always derived from the authenticated account and its role —
never from a role, person, assignment or ownership value supplied in request
data — and reuses the ownership helpers from :mod:`apps.applications.permissions`.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.permissions import owns_application

# Roles that may create, assign, schedule, reassign and otherwise manage tasks.
SURVEY_MANAGE_ROLES = (RoleCode.MANAGER, RoleCode.ADMINISTRATOR)

# Office roles with read-only sight of the whole survey set.
SURVEY_READ_ALL_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.REGISTRATION_OFFICER,
)

# Roles that may invoke a lifecycle action at all. The precise target-state
# rules (assigned-surveyor ownership, self-approval, which role may review) live
# in the workflow service; this only gates the class of caller allowed to try.
SURVEY_LIFECYCLE_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.CADASTRAL_SURVEYOR,
)

# Roles that may read a task's internal audit history. Applicants are excluded.
SURVEY_HISTORY_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.CADASTRAL_SURVEYOR,
)

# Roles for which the personal ``/mine/`` endpoint is meaningful.
SURVEY_MINE_ROLES = (RoleCode.APPLICANT, RoleCode.CADASTRAL_SURVEYOR)

# --- GIS deliverables (Phase 3 — P1d) ----------------------------------------
#
# GIS files are internal to the survey workflow: applicants have no access at
# all. Office roles see the whole set; a surveyor only their own assigned task.

# Roles that may read (list / download) a task's GIS files. Applicants excluded.
SURVEY_GIS_READ_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.CADASTRAL_SURVEYOR,
)

# Roles that may upload a GIS file (the assigned surveyor, or an office manager
# acting on the task). Registration officers are read-only.
SURVEY_GIS_UPLOAD_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.CADASTRAL_SURVEYOR,
)

# Roles that may delete a GIS file (office managers, or the assigned surveyor
# removing their own deliverable before approval).
SURVEY_GIS_MANAGE_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.CADASTRAL_SURVEYOR,
)

_LIFECYCLE_ACTIONS = frozenset(
    {"start", "submit", "return_for_correction", "approve", "cancel"}
)


def can_view_survey(user, task) -> bool:
    """True when ``user`` may read ``task``.

    Managers, administrators and registration officers see everything; a
    surveyor only their assigned tasks; an applicant only surveys for
    applications they participate in as an applicant/joint applicant.
    """
    code = get_role_code(user)
    if code in SURVEY_READ_ALL_ROLES:
        return True
    if code == RoleCode.CADASTRAL_SURVEYOR:
        return task.assigned_surveyor_id == getattr(user, "pk", None)
    if code == RoleCode.APPLICANT:
        return owns_application(user, task.application)
    return False


def _is_own_task(user, task) -> bool:
    """True when ``user`` is the surveyor assigned to ``task``."""
    return task.assigned_surveyor_id == getattr(user, "pk", None)


def can_read_survey_gis(user, task) -> bool:
    """True when ``user`` may list or download ``task``'s GIS files.

    Managers, administrators and registration officers see every task; a
    surveyor only their assigned task; applicants (and any other role) never.
    """
    code = get_role_code(user)
    if code in (
        RoleCode.MANAGER,
        RoleCode.ADMINISTRATOR,
        RoleCode.REGISTRATION_OFFICER,
    ):
        return True
    if code == RoleCode.CADASTRAL_SURVEYOR:
        return _is_own_task(user, task)
    return False


def can_upload_survey_gis(user, task) -> bool:
    """True when ``user`` may upload a GIS file against ``task``."""
    code = get_role_code(user)
    if code in (RoleCode.MANAGER, RoleCode.ADMINISTRATOR):
        return True
    if code == RoleCode.CADASTRAL_SURVEYOR:
        return _is_own_task(user, task)
    return False


def can_manage_survey_gis(user, task) -> bool:
    """True when ``user`` may delete a GIS file from ``task``."""
    code = get_role_code(user)
    if code in (RoleCode.MANAGER, RoleCode.ADMINISTRATOR):
        return True
    if code == RoleCode.CADASTRAL_SURVEYOR:
        return _is_own_task(user, task)
    return False


class SurveyTaskPermission(BasePermission):
    """Action-aware access rules.

    Management actions (create/update) are limited to office managers; lifecycle
    actions are gated by :data:`SURVEY_LIFECYCLE_ROLES` and then refined by the
    workflow service; ``mine`` is personal and ``history`` is office-only.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        code = get_role_code(user)
        if code is None:
            return False
        action = getattr(view, "action", None)
        if action in _LIFECYCLE_ACTIONS:
            return code in SURVEY_LIFECYCLE_ROLES
        if action == "history":
            return code in SURVEY_HISTORY_ROLES
        if action == "mine":
            return code in SURVEY_MINE_ROLES
        if action == "files":
            if request.method in SAFE_METHODS:
                return code in SURVEY_GIS_READ_ROLES
            return code in SURVEY_GIS_UPLOAD_ROLES
        if action == "file_download":
            return code in SURVEY_GIS_READ_ROLES
        if action == "file_delete":
            return code in SURVEY_GIS_MANAGE_ROLES
        if request.method in SAFE_METHODS:
            return True
        return code in SURVEY_MANAGE_ROLES

    def has_object_permission(self, request, view, obj) -> bool:
        code = get_role_code(request.user)
        action = getattr(view, "action", None)
        if action in _LIFECYCLE_ACTIONS:
            return code in SURVEY_LIFECYCLE_ROLES
        if action == "history":
            if code == RoleCode.CADASTRAL_SURVEYOR:
                return obj.assigned_surveyor_id == getattr(request.user, "pk", None)
            return code in SURVEY_HISTORY_ROLES
        if action == "files":
            if request.method in SAFE_METHODS:
                return can_read_survey_gis(request.user, obj)
            return can_upload_survey_gis(request.user, obj)
        if action == "file_download":
            return can_read_survey_gis(request.user, obj)
        if action == "file_delete":
            return can_manage_survey_gis(request.user, obj)
        if request.method in SAFE_METHODS:
            return can_view_survey(request.user, obj)
        return code in SURVEY_MANAGE_ROLES
