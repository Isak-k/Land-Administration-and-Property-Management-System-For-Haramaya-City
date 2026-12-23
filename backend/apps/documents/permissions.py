"""Access rules for the document management API.

Applicants may only reach documents that belong to applications on which they
are an applicant (or joint applicant); office staff see the whole document set.
Every decision is derived from the authenticated account and its role — never
from a role, person or ownership value supplied in request data — and reuses the
corrected ownership logic from :mod:`apps.applications.permissions`.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.permissions import is_staff_role, is_terminal, owns_application
from apps.documents.models import DocumentVerificationStatus

# Who may attach a file to an application. Surveyors are read-only here.
DOCUMENT_UPLOAD_ROLES = (
    RoleCode.APPLICANT,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
)

# Who may verify or reject a document (review roles).
DOCUMENT_VERIFY_ROLES = (
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
)

# Who may freely edit or remove a stored document (office maintenance).
DOCUMENT_MANAGE_ROLES = (
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
)


def can_view_document(user, application) -> bool:
    """Staff see every document; an applicant only their own applications'."""
    return is_staff_role(user) or owns_application(user, application)


def can_upload_to(user, application) -> bool:
    """True when ``user`` may attach a document to ``application``."""
    code = get_role_code(user)
    if code == RoleCode.APPLICANT:
        return owns_application(user, application)
    return code in DOCUMENT_UPLOAD_ROLES


def can_verify_document(user) -> bool:
    return get_role_code(user) in DOCUMENT_VERIFY_ROLES


def can_manage_document(user) -> bool:
    return get_role_code(user) in DOCUMENT_MANAGE_ROLES


class DocumentRequirementPermission(BasePermission):
    """Read the requirement catalogue by any authenticated user; write by admins."""

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if get_role_code(user) is None:
            return False
        if request.method in SAFE_METHODS:
            return True
        return get_role_code(user) == RoleCode.ADMINISTRATOR


class ApplicationDocumentPermission(BasePermission):
    """Object-level rules for a stored application document.

    - Read (retrieve/download): the parent application's visibility.
    - Verify/reject: review roles only.
    - Edit/delete: office maintenance roles; applicants may remove only their
      own pending documents. Verified documents are frozen against everyone but
      an administrator.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user and user.is_authenticated and get_role_code(user) is not None
        )

    def has_object_permission(self, request, view, obj) -> bool:
        action = getattr(view, "action", None)

        if action in {"retrieve", "download"}:
            return can_view_document(request.user, obj.application)
        if action in {"verify", "reject"}:
            return can_verify_document(request.user)
        if action in {"update", "partial_update"}:
            return self._can_edit(request.user, obj)
        if action == "destroy":
            return self._can_delete(request.user, obj)
        return False

    def _can_edit(self, user, obj) -> bool:
        # A closed application's documents are frozen, and a document may only
        # be edited while it is still PENDING. Once VERIFIED or REJECTED it is
        # immutable for every role (a future resubmission workflow would lift
        # the REJECTED freeze explicitly).
        if is_terminal(obj.application):
            return False
        if obj.verification_status != DocumentVerificationStatus.PENDING:
            return False
        if get_role_code(user) == RoleCode.ADMINISTRATOR:
            return True
        return can_manage_document(user)

    def _can_delete(self, user, obj) -> bool:
        # Only a PENDING document may be deleted (see ``_can_edit``); the
        # applicant/staff authorization split is unchanged within that window.
        if is_terminal(obj.application):
            return False
        if obj.verification_status != DocumentVerificationStatus.PENDING:
            return False
        code = get_role_code(user)
        if code == RoleCode.ADMINISTRATOR:
            return True
        if code == RoleCode.APPLICANT:
            return owns_application(user, obj.application)
        return can_manage_document(user)
