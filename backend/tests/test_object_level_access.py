"""Applicant object-level data isolation on the Person resource."""

import pytest
from django.urls import reverse

from apps.accounts.models import Person
from apps.accounts.roles import RoleCode
from tests.helpers import authenticated_client, make_person, make_user_for_role


def _applicant_with_person(email: str):
    user = make_user_for_role(RoleCode.APPLICANT, email=email, with_person=False)
    person = make_person()
    user.person = person
    user.save(update_fields=["person"])
    return user, person


@pytest.mark.django_db
def test_applicant_list_returns_only_their_own_person():
    user_a, person_a = _applicant_with_person("a@example.com")
    _, person_b = _applicant_with_person("b@example.com")

    client = authenticated_client(user_a)
    response = client.get(reverse("person-list"))
    assert response.status_code == 200

    ids = [row["id"] for row in response.json()["results"]]
    assert ids == [person_a.pk]
    assert person_b.pk not in ids


@pytest.mark.django_db
def test_applicant_can_retrieve_own_person():
    user_a, person_a = _applicant_with_person("a@example.com")
    client = authenticated_client(user_a)
    response = client.get(reverse("person-detail", args=[person_a.pk]))
    assert response.status_code == 200
    assert response.json()["id"] == person_a.pk


@pytest.mark.django_db
def test_applicant_cannot_retrieve_or_patch_another_person():
    user_a, _ = _applicant_with_person("a@example.com")
    _, person_b = _applicant_with_person("b@example.com")
    original = Person.objects.get(pk=person_b.pk).last_name

    client = authenticated_client(user_a)
    assert client.get(reverse("person-detail", args=[person_b.pk])).status_code == 404
    assert (
        client.patch(
            reverse("person-detail", args=[person_b.pk]),
            {"phone": "+251900000000"},
            content_type="application/json",
        ).status_code
        == 404
    )

    person_b.refresh_from_db()
    assert person_b.last_name == original


@pytest.mark.django_db
def test_applicant_patch_own_person_only_changes_contact_fields():
    user_a, person_a = _applicant_with_person("a@example.com")
    original_first_name = person_a.first_name

    client = authenticated_client(user_a)
    response = client.patch(
        reverse("person-detail", args=[person_a.pk]),
        {"phone": "+251911111111", "first_name": "Tampered"},
        content_type="application/json",
    )
    assert response.status_code == 200

    person_a.refresh_from_db()
    assert person_a.phone == "+251911111111"
    # The privileged field is not part of the self-update serializer.
    assert person_a.first_name == original_first_name


@pytest.mark.django_db
def test_staff_can_retrieve_any_person():
    _, person_b = _applicant_with_person("b@example.com")
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    response = client.get(reverse("person-detail", args=[person_b.pk]))
    assert response.status_code == 200
    assert response.json()["id"] == person_b.pk
