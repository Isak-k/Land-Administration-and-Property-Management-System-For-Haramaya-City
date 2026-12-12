import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.accounts.models import UserAccount
from tests.helpers import make_person, make_role


@pytest.mark.django_db
def test_person_national_id_unique_when_present():
    make_person(national_id="ID-1")
    with pytest.raises(IntegrityError):
        make_person(first_name="Other", last_name="Person", national_id="ID-1")


@pytest.mark.django_db
def test_person_allows_blank_national_id():
    a = make_person(national_id=None)
    b = make_person(first_name="B", last_name="C", national_id=None)
    assert a.pk != b.pk


@pytest.mark.django_db
def test_role_codes_are_unique():
    make_role(code="MANAGER", name="Manager")
    with pytest.raises(IntegrityError):
        make_role(code="MANAGER", name="Another Manager")


@pytest.mark.django_db
def test_user_account_requires_role_unless_superuser():
    user = UserAccount(email="nobody@example.com")
    user.set_password("x")
    with pytest.raises(ValidationError):
        user.full_clean()

    superuser = UserAccount(email="admin@example.com", is_superuser=True, is_staff=True)
    superuser.set_password("x")
    superuser.full_clean()


@pytest.mark.django_db
def test_user_account_links_person_and_role_without_subclasses():
    person = make_person()
    role = make_role()
    user = UserAccount.objects.create_user(
        email="staff@example.com",
        password="secret123",
        person=person,
        role=role,
    )
    assert user.person == person
    assert user.role == role
    assert user.full_name == person.full_name
    assert not hasattr(UserAccount, "applicant_ptr")
