"""Server-side role authorization.

Frontend route guards are UX only; every permission decision is made here, on
the server, against the authenticated ``UserAccount`` and its ``Role``.

The helpers are deliberately small and dependency-free (aside from the role
constants) so they can be reused by any app's views.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.roles import RoleCode


def get_role_code(user) -> str | None:
    """Return the canonical role code for ``user``, or ``None`` when absent."""
    if not user or not getattr(user, "is_authenticated", False):
        return None
    role = getattr(user, "role", None)
    return getattr(role, "code", None)


def has_any_role(user, *codes: str) -> bool:
    code = get_role_code(user)
    return code is not None and code in codes


class IsAdministrator(BasePermission):
    """Only accounts whose role is ``ADMINISTRATOR``."""

    message = "Administrator role required."

    def has_permission(self, request, view) -> bool:
        return get_role_code(request.user) == RoleCode.ADMINISTRATOR


class IsStaffMember(BasePermission):
    """Any authenticated non-applicant role (administrator, manager, officer, surveyor)."""

    message = "An office staff role is required."

    def has_permission(self, request, view) -> bool:
        return has_any_role(
            request.user,
            RoleCode.ADMINISTRATOR,
            RoleCode.MANAGER,
            RoleCode.REGISTRATION_OFFICER,
            RoleCode.CADASTRAL_SURVEYOR,
        )


def role_required(*codes: str):
    """Factory returning a permission class allowing only the given role codes."""

    class _RoleRequired(BasePermission):
        message = "You do not have permission to perform this action."

        def has_permission(self, request, view) -> bool:
            return has_any_role(request.user, *codes)

    return _RoleRequired


class PersonPermission(BasePermission):
    """Access rules for the Person resource.

    - Read (list/retrieve): office staff who work with people, or an applicant
      reading only their own record (enforced again at object level).
    - Create: registration officer or administrator (e.g. a walk-in person).
    - Update: registration officer or administrator, or an applicant updating
      their own contact details (enforced again at object level).
    """

    read_roles = (
        RoleCode.ADMINISTRATOR,
        RoleCode.MANAGER,
        RoleCode.REGISTRATION_OFFICER,
    )
    write_roles = (
        RoleCode.ADMINISTRATOR,
        RoleCode.REGISTRATION_OFFICER,
    )

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        code = get_role_code(request.user)
        if code is None:
            return False
        if request.method in SAFE_METHODS:
            return code in self.read_roles or code == RoleCode.APPLICANT
        if request.method == "POST":
            return code in self.write_roles
        # PATCH/PUT
        return code in self.write_roles or code == RoleCode.APPLICANT

    def has_object_permission(self, request, view, obj) -> bool:
        code = get_role_code(request.user)
        if code in self.read_roles:
            return True
        # Applicant: only the Person linked to their own account.
        return obj.pk == getattr(request.user, "person_id", None)
