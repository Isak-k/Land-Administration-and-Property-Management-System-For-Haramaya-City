"""Access rules for the land / parcel read API (Stage 1).

Stage 1 is strictly read-only. Every decision is derived from the authenticated
account's role only — never from a role, person or ownership value supplied in
request data.

Two role sets exist:

- :data:`LAND_READ_ROLES` may read parcels and buildings at all. ``APPLICANT``
  is deliberately absent and is refused with ``403``.
- :data:`LAND_INTERNAL_ROLES` may additionally see ownership identities/shares
  and every internal notes/remarks/reference-description field. The
  ``CADASTRAL_SURVEYOR`` is deliberately absent from this set.
"""

from __future__ import annotations

from rest_framework.permissions import BasePermission

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode

# Roles allowed to read parcels and buildings.
LAND_READ_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.CADASTRAL_SURVEYOR,
)

# Roles that may see ownership identities/shares and all internal notes/remarks.
LAND_INTERNAL_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.REGISTRATION_OFFICER,
)


def can_read_land(user) -> bool:
    """True when ``user`` may read parcel/building records."""
    return get_role_code(user) in LAND_READ_ROLES


def can_view_ownership(user) -> bool:
    """True when ``user`` may see ownership identities and shares."""
    return get_role_code(user) in LAND_INTERNAL_ROLES


def can_view_internal_notes(user) -> bool:
    """True when ``user`` may see internal notes, remarks and descriptions."""
    return get_role_code(user) in LAND_INTERNAL_ROLES


class LandReadPermission(BasePermission):
    """Allow the four read roles; refuse every other role (``403``).

    ``IsAuthenticated`` (listed first on the viewset) handles the anonymous
    case; this class narrows the authenticated caller to the read roles.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated):
            return False
        return can_read_land(user)
