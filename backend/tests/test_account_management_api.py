"""Administrator-only personnel/account management."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import Person, UserAccount
from apps.accounts.roles import RoleCode
from apps.accounts.views import UserAccountViewSet
from apps.audit.models import ActivityLog
from tests.helpers import authenticated_client, make_person, make_user_for_role


def _admin_client():
    admin = make_user_for_role(RoleCode.ADMINISTRATOR, email="admin@example.com")
    return admin, authenticated_client(admin)


def _create_payload(person_id, **overrides):
    payload = {
        "email": "officer@haramaya.gov.et",
        "password": "brand-new-pass-456",
        "person_id": person_id,
        "role_code": RoleCode.REGISTRATION_OFFICER,
    }
    payload.update(overrides)
    return payload


@pytest.mark.django_db
def test_administrator_creates_account_with_linked_person_and_role():
    _, client = _admin_client()
    person = make_person(first_name="Hana", last_name="Tesfaye")
    persons_before = Person.objects.count()

    response = client.post(
        reverse("user-account-list"), _create_payload(person.pk), content_type="application/json"
    )
    assert response.status_code == 201

    body = response.json()
    assert body["email"] == "officer@haramaya.gov.et"
    assert body["role"]["code"] == RoleCode.REGISTRATION_OFFICER
    assert body["person"]["id"] == person.pk
    assert body["person"]["first_name"] == "Hana"
    assert "password" not in response.content.decode()

    user = UserAccount.objects.get(email="officer@haramaya.gov.et")
    assert user.check_password("brand-new-pass-456")
    assert user.person_id == person.pk
    assert not user.is_staff and not user.is_superuser
    # The supplied Person is reused, never duplicated.
    assert Person.objects.count() == persons_before


@pytest.mark.django_db
def test_create_account_rejects_unknown_role_code_and_duplicate_email():
    _, client = _admin_client()
    person = make_person()

    bad_role = client.post(
        reverse("user-account-list"),
        _create_payload(person.pk, role_code="WIZARD"),
        content_type="application/json",
    )
    assert bad_role.status_code == 400
    assert "role_code" in bad_role.json()

    first = client.post(
        reverse("user-account-list"), _create_payload(person.pk), content_type="application/json"
    )
    assert first.status_code == 201

    other_person = make_person()
    duplicate = client.post(
        reverse("user-account-list"),
        _create_payload(other_person.pk),
        content_type="application/json",
    )
    assert duplicate.status_code == 400
    assert "email" in duplicate.json()


@pytest.mark.django_db
def test_create_account_requires_person_id():
    _, client = _admin_client()
    payload = _create_payload(1)
    payload.pop("person_id")

    response = client.post(reverse("user-account-list"), payload, content_type="application/json")
    assert response.status_code == 400
    assert "person_id" in response.json()
    assert not UserAccount.objects.filter(email="officer@haramaya.gov.et").exists()


@pytest.mark.django_db
def test_create_account_rejects_nonexistent_person_id():
    _, client = _admin_client()
    response = client.post(
        reverse("user-account-list"),
        _create_payload(999999),
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "person_id" in response.json()
    assert not UserAccount.objects.filter(email="officer@haramaya.gov.et").exists()


@pytest.mark.django_db
def test_create_account_rejects_person_already_linked_to_an_account():
    _, client = _admin_client()
    person = make_person()

    first = client.post(
        reverse("user-account-list"), _create_payload(person.pk), content_type="application/json"
    )
    assert first.status_code == 201

    # A different email, but the same Person: still rejected.
    response = client.post(
        reverse("user-account-list"),
        _create_payload(person.pk, email="second-officer@haramaya.gov.et"),
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "person_id" in response.json()
    assert UserAccount.objects.filter(person=person).count() == 1


@pytest.mark.django_db
def test_account_create_and_update_are_audited():
    _, client = _admin_client()
    person = make_person()
    created = client.post(
        reverse("user-account-list"), _create_payload(person.pk), content_type="application/json"
    )
    user_id = created.json()["id"]
    assert ActivityLog.objects.filter(
        action="account_created", entity_type="UserAccount", entity_id=str(user_id)
    ).exists()

    updated = client.patch(
        reverse("user-account-detail", args=[user_id]),
        {"role_code": RoleCode.MANAGER},
        content_type="application/json",
    )
    assert updated.status_code == 200
    assert updated.json()["role"]["code"] == RoleCode.MANAGER
    assert ActivityLog.objects.filter(action="account_updated", entity_id=str(user_id)).exists()


@pytest.mark.django_db
def test_deactivate_blocks_login_and_activate_restores_it():
    _, client = _admin_client()
    user = make_user_for_role(
        RoleCode.REGISTRATION_OFFICER, email="officer2@example.com", with_person=False
    )

    assert client.post(reverse("user-account-deactivate", args=[user.pk])).status_code == 204
    user.refresh_from_db()
    assert user.is_active is False

    # An inactive account can no longer authenticate.
    assert (
        Client()
        .post(
            reverse("auth-login"),
            {"email": user.email, "password": "test-pass-123"},
            content_type="application/json",
        )
        .status_code
        == 401
    )

    assert client.post(reverse("user-account-activate", args=[user.pk])).status_code == 200
    user.refresh_from_db()
    assert user.is_active is True


@pytest.mark.django_db
def test_administrator_cannot_deactivate_their_own_account():
    admin, client = _admin_client()
    response = client.post(reverse("user-account-deactivate", args=[admin.pk]))
    assert response.status_code == 400
    admin.refresh_from_db()
    assert admin.is_active is True


@pytest.mark.django_db
def test_last_active_administrator_is_protected():
    """The lockout guard: the sole active administrator cannot be deactivated."""
    admin = make_user_for_role(RoleCode.ADMINISTRATOR, email="solo-admin@example.com")
    assert UserAccountViewSet._is_last_active_administrator(admin) is True

    second = make_user_for_role(RoleCode.ADMINISTRATOR, email="second-admin@example.com")
    assert UserAccountViewSet._is_last_active_administrator(admin) is False
    assert UserAccountViewSet._is_last_active_administrator(second) is False


@pytest.mark.django_db
def test_administrator_can_set_a_temporary_password():
    _, client = _admin_client()
    user = make_user_for_role(RoleCode.MANAGER, email="manager-x@example.com", with_person=False)

    response = client.post(
        reverse("user-account-set-password", args=[user.pk]),
        {"new_password": "another-new-pass-789"},
        content_type="application/json",
    )
    assert response.status_code == 200

    user.refresh_from_db()
    assert user.check_password("another-new-pass-789")


@pytest.mark.django_db
def test_account_list_is_searchable_paginated_and_excludes_secrets():
    _, client = _admin_client()
    make_user_for_role(RoleCode.MANAGER, email="manager-a@example.com", with_person=False)
    make_user_for_role(RoleCode.MANAGER, email="manager-b@example.com", with_person=False)

    response = client.get(reverse("user-account-list"), {"page_size": 2})
    assert response.status_code == 200
    body = response.json()

    assert set(body) == {"count", "next", "previous", "results"}
    assert body["count"] == 3  # the administrator + the two managers
    assert len(body["results"]) == 2
    assert "password" not in response.content.decode()

    search = client.get(reverse("user-account-list"), {"search": "manager-a"})
    assert search.json()["count"] == 1
