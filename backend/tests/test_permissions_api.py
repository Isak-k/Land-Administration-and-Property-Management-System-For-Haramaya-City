"""Server-enforced role permissions: unauthenticated access and per-role access."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.roles import RoleCode
from tests.helpers import authenticated_client, make_user_for_role

ALL_STAFF = [
    RoleCode.MANAGER,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.CADASTRAL_SURVEYOR,
]


def _role_client(code: str):
    return authenticated_client(make_user_for_role(code))


@pytest.mark.django_db
def test_unauthenticated_requests_are_rejected_with_403():
    client = Client()
    for name in ("user-account-list", "role-list", "person-list", "category-list"):
        assert client.get(reverse(name)).status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("code", ALL_STAFF + [RoleCode.APPLICANT])
def test_non_administrators_cannot_list_or_create_accounts(code):
    client = _role_client(code)
    assert client.get(reverse("user-account-list")).status_code == 403
    assert (
        client.post(
            reverse("user-account-list"),
            {
                "email": "x@example.com",
                "password": "brand-new-pass-456",
                "person_id": 1,
                "role_code": RoleCode.APPLICANT,
            },
            content_type="application/json",
        ).status_code
        == 403
    )


@pytest.mark.django_db
def test_administrator_can_list_accounts():
    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    client = authenticated_client(admin)
    assert client.get(reverse("user-account-list")).status_code == 200


@pytest.mark.django_db
def test_roles_endpoint_is_administrator_only():
    assert _role_client(RoleCode.MANAGER).get(reverse("role-list")).status_code == 403
    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    assert authenticated_client(admin).get(reverse("role-list")).status_code == 200


@pytest.mark.django_db
def test_category_read_is_any_authenticated_but_write_is_administrator_only():
    payload = {"category_type": "PARCEL", "code": "RES", "name": "Residential"}

    # Read: any authenticated user.
    assert _role_client(RoleCode.APPLICANT).get(reverse("category-list")).status_code == 200

    # Write: non-administrators are refused.
    assert (
        _role_client(RoleCode.REGISTRATION_OFFICER).post(
            reverse("category-list"), payload, content_type="application/json"
        ).status_code
        == 403
    )

    # Write: administrator succeeds.
    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    response = authenticated_client(admin).post(
        reverse("category-list"), payload, content_type="application/json"
    )
    assert response.status_code == 201


@pytest.mark.django_db
def test_application_type_read_is_any_authenticated_but_write_is_administrator_only():
    payload = {"name": "Transfer", "code": "TRANSFER"}

    assert _role_client(RoleCode.APPLICANT).get(reverse("application-type-list")).status_code == 200
    assert (
        _role_client(RoleCode.MANAGER).post(
            reverse("application-type-list"), payload, content_type="application/json"
        ).status_code
        == 403
    )

    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    assert (
        authenticated_client(admin)
        .post(reverse("application-type-list"), payload, content_type="application/json")
        .status_code
        == 201
    )


@pytest.mark.django_db
def test_person_create_is_officer_or_administrator_only():
    payload = {"first_name": "Hana", "last_name": "Tesfaye"}

    # Applicant and manager may not create a person record.
    assert (
        _role_client(RoleCode.APPLICANT).post(
            reverse("person-list"), payload, content_type="application/json"
        ).status_code
        == 403
    )
    assert (
        _role_client(RoleCode.MANAGER).post(
            reverse("person-list"), payload, content_type="application/json"
        ).status_code
        == 403
    )

    # Registration officer and administrator may.
    assert (
        _role_client(RoleCode.REGISTRATION_OFFICER).post(
            reverse("person-list"), payload, content_type="application/json"
        ).status_code
        == 201
    )
    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    assert (
        authenticated_client(admin)
        .post(reverse("person-list"), payload, content_type="application/json")
        .status_code
        == 201
    )


@pytest.mark.django_db
def test_accounts_me_alias_is_available_to_any_authenticated_user():
    client = _role_client(RoleCode.APPLICANT)
    response = client.get(reverse("account-me"))
    assert response.status_code == 200
    assert response.json()["role"]["code"] == RoleCode.APPLICANT
