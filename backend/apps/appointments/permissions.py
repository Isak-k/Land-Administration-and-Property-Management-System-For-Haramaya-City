"""Access rules for the appointment management API.

Visibility is always derived from the authenticated account and its role —
never from a role, applicant id or ownership value supplied in request data —
and reuses the ownership helpers from :mod:`apps.applications.permissions`.

Role matrix (approved):

* ``schedule`` — manager and administrator only (read the active schedule, and
  create one).
* ``schedule_detail`` — manager and administrator only (update a schedule).
* ``slots``    — applicant, registration officer, manager and administrator.
* ``mine``     — applicant only; other roles receive 403.
* ``list``     — registration officer, manager and administrator only.
* ``retrieve`` — the above office roles see any appointment; an applicant only
  appointments tied to applications they own.
* ``create``   — applicant (for applications they own), registration officer,
  manager and administrator. Ownership is re-checked server-side against the
  application; a client-supplied identity never grants access.
* ``cancel``   — applicant (for appointments they own), registration officer,
  manager and administrator.
* ``complete`` / ``no_show`` — registration officer, manager and administrator
  only.
* ``partial_update`` (reschedule) — applicant (for appointments they own),
  registration officer, manager and administrator. Ownership is re-checked in
  the workflow against the locked appointment.

Surveyors (``CADASTRAL_SURVEYOR``) and any other role get no appointment access.
"""

from rest_framework.permissions import BasePermission

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.models import ApplicationStatus
from apps.applications.permissions import is_terminal, owns_application

# Office roles with read-only sight of the whole appointment book.
APPOINTMENT_READ_ALL_ROLES = (
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
)

# Roles permitted to create a booking. Applicants are further constrained to
# applications they own (checked against the locked application in the view).
APPOINTMENT_CREATE_ROLES = (
    RoleCode.APPLICANT,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
)

# Office roles that may cancel any BOOKED appointment.
APPOINTMENT_CANCEL_STAFF_ROLES = (
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
)

# Roles permitted to reach the cancellation endpoint: office roles plus an
# applicant (who is further limited to their own appointment).
APPOINTMENT_CANCEL_ROLES = (RoleCode.APPLICANT,) + APPOINTMENT_CANCEL_STAFF_ROLES

# Office roles that may complete or mark an appointment no-show.
APPOINTMENT_LIFECYCLE_ROLES = (
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
)

# Roles permitted to reach the reschedule endpoint: office roles plus an
# applicant (who is further limited, in the workflow, to their own appointment).
APPOINTMENT_RESCHEDULE_ROLES = (RoleCode.APPLICANT,) + APPOINTMENT_CANCEL_STAFF_ROLES

# Roles permitted to read the active appointment schedule (office managers).
APPOINTMENT_SCHEDULE_ROLES = (RoleCode.MANAGER, RoleCode.ADMINISTRATOR)

# Roles permitted to browse bookable slots.
APPOINTMENT_SLOT_ROLES = (
    RoleCode.APPLICANT,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
)

# Roles for which the personal ``/mine/`` endpoint is meaningful.
APPOINTMENT_MINE_ROLES = (RoleCode.APPLICANT,)


def can_view_appointment(user, appointment) -> bool:
    """True when ``user`` may read ``appointment``.

    Office read roles see every appointment; an applicant only appointments on
    applications they own as an applicant/joint applicant. Every other role is
    refused.
    """
    code = get_role_code(user)
    if code in APPOINTMENT_READ_ALL_ROLES:
        return True
    if code == RoleCode.APPLICANT:
        return owns_application(user, appointment.application)
    return False


def is_bookable_application(application) -> bool:
    """True when ``application`` is in a state that may be booked.

    Only submitted, non-terminal applications are eligible: drafts have not
    entered the workflow yet, and terminal states (rejected, completed,
    withdrawn) are closed.
    """
    if application.status == ApplicationStatus.DRAFT:
        return False
    return not is_terminal(application)


class AppointmentPermission(BasePermission):
    """Action-aware access rules for the appointment read API.

    The class gates access to each action; per-object ownership for an
    applicant is re-checked in :meth:`has_object_permission` and, for list and
    detail, by the role-scoped queryset.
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
        if action == "create":
            return code in APPOINTMENT_CREATE_ROLES
        if action in ("schedule", "schedule_detail"):
            return code in APPOINTMENT_SCHEDULE_ROLES
        if action == "slots":
            return code in APPOINTMENT_SLOT_ROLES
        if action == "mine":
            return code in APPOINTMENT_MINE_ROLES
        if action == "list":
            return code in APPOINTMENT_READ_ALL_ROLES
        if action == "retrieve":
            return code in APPOINTMENT_READ_ALL_ROLES or code == RoleCode.APPLICANT
        if action == "cancel":
            return code in APPOINTMENT_CANCEL_ROLES
        if action in ("complete", "no_show"):
            return code in APPOINTMENT_LIFECYCLE_ROLES
        if action == "partial_update":
            return code in APPOINTMENT_RESCHEDULE_ROLES
        return False

    def has_object_permission(self, request, view, obj) -> bool:
        return can_view_appointment(request.user, obj)
