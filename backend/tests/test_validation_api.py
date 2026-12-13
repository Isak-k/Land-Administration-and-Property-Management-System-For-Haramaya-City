"""Serializer validation and mass-assignment protection."""

import pytest
from django.urls import reverse

from apps.accounts.models import UserAccount
from apps.accounts.roles import RoleCode
from tests.helpers import authenticated_client, make_person, make_user_for_role


def _admin_client():
    admin = make_user_for_role(RoleCode.ADMINISTRATOR, email="admin@example.com")
    return admin, authenticated_client(admin)


@pytest.mark.django_db
def test_privileged_account_fields_are_not_mass_assignable():
    _, client = _admin_client()
    person = make_person()
    response = client.post(
        reverse("user-account-list"),
        {
            "email": "new-officer@example.com",
            "password": "brand-new-pass-456",
            "person_id": person.pk,
            "role_code": RoleCode.REGISTRATION_OFFICER,
            "is_staff": True,
            "is_superuser": True,
            "is_active": False,
        },
        content_type="application/json",
    )
    assert response.status_code == 201

    user = UserAccount.objects.get(email="new-officer@example.com")
    assert user.is_staff is False
    assert user.is_superuser is False
    assert user.is_active is True


@pytest.mark.django_db
def test_account_create_rejects_weak_password():
    _, client = _admin_client()
    person = make_person()
    response = client.post(
        reverse("user-account-list"),
        {
            "email": "weak@example.com",
            "password": "123",
            "person_id": person.pk,
            "role_code": RoleCode.MANAGER,
        },
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "password" in response.json()
    assert not UserAccount.objects.filter(email="weak@example.com").exists()


@pytest.mark.django_db
def test_set_password_rejects_weak_password():
    _, client = _admin_client()
    user = make_user_for_role(RoleCode.MANAGER, email="m@example.com", with_person=False)
    response = client.post(
        reverse("user-account-set-password", args=[user.pk]),
        {"new_password": "123"},
        content_type="application/json",
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_person_create_rejects_duplicate_national_id_and_missing_names():
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    first = client.post(
        reverse("person-list"),
        {"first_name": "A", "last_name": "B", "national_id": "NID-1"},
        content_type="application/json",
    )
    assert first.status_code == 201

    duplicate = client.post(
        reverse("person-list"),
        {"first_name": "C", "last_name": "D", "national_id": "NID-1"},
        content_type="application/json",
    )
    assert duplicate.status_code == 400
    assert "national_id" in duplicate.json()

    missing = client.post(
        reverse("person-list"), {"first_name": "NoLastName"}, content_type="application/json"
    )
    assert missing.status_code == 400


@pytest.mark.django_db
def test_application_type_create_rejects_duplicate_and_missing_fields():
    admin, client = _admin_client()

    first = client.post(
        reverse("application-type-list"),
        {"name": "Transfer", "code": "TRANSFER"},
        content_type="application/json",
    )
    assert first.status_code == 201

    duplicate = client.post(
        reverse("application-type-list"),
        {"name": "Transfer", "code": "TRANSFER-2"},
        content_type="application/json",
    )
    assert duplicate.status_code == 400

    missing_name = client.post(
        reverse("application-type-list"), {"code": "NO-NAME"}, content_type="application/json"
    )
    assert missing_name.status_code == 400


@pytest.mark.django_db
def test_category_create_rejects_duplicate_type_and_code_pair():
    admin, client = _admin_client()
    payload = {"category_type": "PARCEL", "code": "RES", "name": "Residential"}

    assert (
        client.post(
            reverse("category-list"), payload, content_type="application/json"
        ).status_code
        == 201
    )
    duplicate = client.post(
        reverse("category-list"),
        {**payload, "name": "Residential (dup)"},
        content_type="application/json",
    )
    assert duplicate.status_code == 400


@pytest.mark.django_db
def test_invalid_pagination_page_returns_404():
    admin, client = _admin_client()
    response = client.get(reverse("user-account-list"), {"page": "not-a-number"})
    assert response.status_code == 404


@pytest.mark.django_db
def test_domain_error_uses_detail_key():
    admin, client = _admin_client()
    response = client.post(reverse("user-account-deactivate", args=[admin.pk]))
    assert response.status_code == 400
    assert "detail" in response.json()
