"""Authentication API: CSRF bootstrap, login/logout, current user, password change."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.accounts.roles import RoleCode
from tests.helpers import authenticated_client, make_user_for_role

UserAccount = get_user_model()


@pytest.mark.django_db
def test_csrf_endpoint_sets_csrf_cookie():
    client = Client(enforce_csrf_checks=True)
    response = client.get(reverse("auth-csrf"))
    assert response.status_code == 204
    assert "csrftoken" in response.cookies


@pytest.mark.django_db
def test_login_success_returns_profile_sets_session_and_never_leaks_secrets():
    user = make_user_for_role(RoleCode.APPLICANT)
    client = Client()

    response = client.post(
        reverse("auth-login"),
        {"email": user.email, "password": "test-pass-123"},
        content_type="application/json",
    )
    assert response.status_code == 200

    body = response.json()
    assert body["email"] == user.email
    assert body["role"]["code"] == RoleCode.APPLICANT
    assert body["full_name"] == user.person.full_name

    # No secret material is ever returned.
    serialized = response.content.decode()
    assert "password" not in serialized
    assert "session" not in serialized.lower()

    # A session cookie is set and the session is usable.
    assert "sessionid" in response.cookies
    assert client.get(reverse("auth-me")).status_code == 200


@pytest.mark.django_db
def test_login_wrong_password_and_unknown_email_share_generic_401():
    user = make_user_for_role(RoleCode.MANAGER)
    client = Client()

    wrong = client.post(
        reverse("auth-login"),
        {"email": user.email, "password": "not-the-password"},
        content_type="application/json",
    )
    unknown = client.post(
        reverse("auth-login"),
        {"email": "nobody@example.com", "password": "whatever"},
        content_type="application/json",
    )

    assert wrong.status_code == 401
    assert unknown.status_code == 401
    # Identical body: no account enumeration.
    assert wrong.json() == unknown.json() == {"detail": "Invalid credentials."}


@pytest.mark.django_db
def test_login_inactive_account_returns_401_without_enumeration():
    user = make_user_for_role(RoleCode.REGISTRATION_OFFICER, is_active=False)
    client = Client()

    response = client.post(
        reverse("auth-login"),
        {"email": user.email, "password": "test-pass-123"},
        content_type="application/json",
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid credentials."}
    assert "sessionid" not in response.cookies


@pytest.mark.django_db
def test_login_validation_error_returns_400():
    client = Client()
    response = client.post(
        reverse("auth-login"),
        {"email": "not-an-email"},
        content_type="application/json",
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_me_requires_authentication():
    client = Client()
    assert client.get(reverse("auth-me")).status_code == 403


@pytest.mark.django_db
def test_me_returns_current_user_profile():
    user = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(user)

    response = client.get(reverse("auth-me"))
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user.pk
    assert body["role"]["code"] == RoleCode.MANAGER
    assert body["person"]["id"] == user.person_id


@pytest.mark.django_db
def test_logout_clears_the_session():
    user = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(user)

    assert client.post(reverse("auth-logout")).status_code == 204
    assert client.get(reverse("auth-me")).status_code == 403


@pytest.mark.django_db
def test_password_change_updates_password_and_preserves_session():
    user = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(user)

    response = client.post(
        reverse("auth-password-change"),
        {"current_password": "test-pass-123", "new_password": "brand-new-pass-456"},
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json() == {"detail": "Password updated."}

    # The existing session survives the password change.
    assert client.get(reverse("auth-me")).status_code == 200

    # The new password authenticates; the old one no longer does.
    user.refresh_from_db()
    assert user.check_password("brand-new-pass-456")
    fresh = Client()
    assert (
        fresh.post(
            reverse("auth-login"),
            {"email": user.email, "password": "brand-new-pass-456"},
            content_type="application/json",
        ).status_code
        == 200
    )


@pytest.mark.django_db
def test_password_change_rejects_wrong_current_password():
    user = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(user)

    response = client.post(
        reverse("auth-password-change"),
        {"current_password": "wrong", "new_password": "brand-new-pass-456"},
        content_type="application/json",
    )
    assert response.status_code == 400
    user.refresh_from_db()
    assert user.check_password("test-pass-123")


@pytest.mark.django_db
def test_password_change_rejects_weak_new_password():
    user = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(user)

    response = client.post(
        reverse("auth-password-change"),
        {"current_password": "test-pass-123", "new_password": "123"},
        content_type="application/json",
    )
    assert response.status_code == 400
    user.refresh_from_db()
    assert user.check_password("test-pass-123")
