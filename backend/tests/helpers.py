"""Small builders used by model tests. No third-party factory library."""

from decimal import Decimal

from django.contrib.gis.geos import Polygon
from django.test import Client

from apps.accounts.models import Person, Role, UserAccount
from apps.accounts.roles import RoleCode
from apps.applications.models import Application, ApplicationType
from apps.land.models import LandParcel


def make_person(**kwargs) -> Person:
    defaults = {
        "first_name": "Amina",
        "last_name": "Bekele",
        "national_id": kwargs.pop("national_id", None),
    }
    defaults.update(kwargs)
    return Person.objects.create(**defaults)


def make_role(**kwargs) -> Role:
    # A non-canonical code/name by default: the five roles the workflow relies
    # on are seeded by a data migration, so a generic builder must not collide
    # with them.
    defaults = {"name": "Test Role", "code": "TEST_ROLE"}
    defaults.update(kwargs)
    return Role.objects.create(**defaults)


def make_user(*, email: str = "officer@example.com", role: Role | None = None, **kwargs) -> UserAccount:
    if role is None:
        role = Role.objects.filter(code="REGISTRATION_OFFICER").first() or make_role()
    password = kwargs.pop("password", "test-pass-123")
    return UserAccount.objects.create_user(email=email, password=password, role=role, **kwargs)


def make_application_type(**kwargs) -> ApplicationType:
    defaults = {"name": "New registration", "code": "NEW_REG"}
    defaults.update(kwargs)
    return ApplicationType.objects.create(**defaults)


def make_application(**kwargs) -> Application:
    application_type = kwargs.pop("application_type", None) or make_application_type()
    return Application.objects.create(application_type=application_type, **kwargs)


def sample_polygon() -> Polygon:
    return Polygon(((38.70, 9.40), (38.71, 9.40), (38.71, 9.41), (38.70, 9.41), (38.70, 9.40)))


def make_parcel(**kwargs) -> LandParcel:
    defaults = {
        "local_reference": kwargs.pop("local_reference", "LP-001"),
        "geometry": sample_polygon(),
        "recorded_area_sqm": Decimal("250.00"),
    }
    defaults.update(kwargs)
    return LandParcel.objects.create(**defaults)


# --- Phase 2: role-aware builders and an authenticated test client ------------


def make_role_for(code: str) -> Role:
    """Return the role for a canonical ``RoleCode``, seeding it if necessary.

    The data migration seeds all five roles, so this normally just fetches.
    ``get_or_create`` keeps the helper robust when a reused test database has
    not yet applied the seed migration.
    """
    name = RoleCode(code).label
    role, _ = Role.objects.get_or_create(code=code, defaults={"name": name, "is_system": True})
    return role


def make_user_for_role(
    code: str,
    *,
    email: str | None = None,
    password: str = "test-pass-123",
    is_active: bool = True,
    with_person: bool = True,
    **kwargs,
) -> UserAccount:
    """Create a ``UserAccount`` carrying the canonical role ``code``."""
    role = make_role_for(code)
    person = make_person() if with_person else None
    email = email or f"{code.lower()}@example.com"
    return UserAccount.objects.create_user(
        email=email,
        password=password,
        role=role,
        person=person,
        is_active=is_active,
        **kwargs,
    )


def authenticated_client(user: UserAccount) -> Client:
    """A Django test client already logged in as ``user`` via session auth.

    CSRF is not enforced by the default test client, matching the way DRF's
    ``SessionAuthentication`` skips CSRF when ``_dont_enforce_csrf_checks`` is
    set. CSRF enforcement itself is covered by a dedicated test that builds a
    client with ``enforce_csrf_checks=True``.
    """
    client = Client()
    client.force_login(user)
    return client
