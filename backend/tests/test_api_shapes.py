"""Response-shape and contract-surface checks."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import Role
from apps.accounts.roles import RoleCode
from tests.helpers import authenticated_client, make_user_for_role


def _admin_client():
    admin = make_user_for_role(RoleCode.ADMINISTRATOR, email="admin@example.com")
    return admin, authenticated_client(admin)


@pytest.mark.django_db
def test_current_user_profile_shape_matches_the_contract():
    user = make_user_for_role(RoleCode.MANAGER)
    body = authenticated_client(user).get(reverse("auth-me")).json()

    assert set(body) == {
        "id",
        "email",
        "full_name",
        "is_active",
        "is_staff",
        "is_superuser",
        "role",
        "person",
    }
    assert set(body["role"]) == {"code", "name"}
    assert set(body["person"]) == {
        "id",
        "full_name",
        "first_name",
        "last_name",
        "national_id",
        "phone",
        "email",
    }


@pytest.mark.django_db
def test_list_endpoints_use_the_documented_pagination_envelope():
    admin, client = _admin_client()
    for name in ("user-account-list", "category-list", "application-type-list", "role-list"):
        body = client.get(reverse(name)).json()
        assert set(body) == {"count", "next", "previous", "results"}, name


@pytest.mark.django_db
def test_role_list_shape_and_seeded_codes():
    _, client = _admin_client()
    results = client.get(reverse("role-list")).json()["results"]

    assert all(set(row) == {"id", "code", "name", "description", "is_system"} for row in results)
    seeded_codes = {row["code"] for row in results if row["is_system"]}
    assert {code.value for code in RoleCode}.issubset(seeded_codes)


@pytest.mark.django_db
def test_five_canonical_roles_are_seeded_by_migration():
    codes = set(Role.objects.filter(is_system=True).values_list("code", flat=True))
    assert {code.value for code in RoleCode}.issubset(codes)


@pytest.mark.django_db
def test_reference_data_resource_shapes():
    admin, client = _admin_client()

    client.post(
        reverse("category-list"),
        {"category_type": "PARCEL", "code": "RES", "name": "Residential"},
        content_type="application/json",
    )
    category = client.get(reverse("category-list")).json()["results"][0]
    assert set(category) == {"id", "category_type", "code", "name", "description", "is_active"}

    client.post(
        reverse("application-type-list"),
        {"name": "Transfer", "code": "TRANSFER"},
        content_type="application/json",
    )
    app_type = client.get(reverse("application-type-list")).json()["results"][0]
    assert set(app_type) == {"id", "name", "code", "description", "is_active", "requires_survey"}


@pytest.mark.django_db
def test_no_drf_api_root_is_exposed():
    """SimpleRouter keeps the API surface explicit: there is no browsable root."""
    assert Client().get("/api/").status_code == 404
