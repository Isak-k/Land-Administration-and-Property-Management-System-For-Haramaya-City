"""Small builders used by model tests. No third-party factory library."""

from decimal import Decimal

from django.contrib.gis.geos import Polygon

from apps.accounts.models import Person, Role, UserAccount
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
    defaults = {"name": "Registration Officer", "code": "REGISTRATION_OFFICER"}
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
