"""Serializers for authentication, current user, personnel and reference roles.

Security notes:
- ``password`` is always write-only and is never serialized back out.
- ``role``, ``is_staff``, ``is_superuser`` and ``is_active`` are not mass
  assignable through ordinary endpoints; they change only via the
  administrator-only account actions.
"""

from __future__ import annotations

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import Person, Role, UserAccount
from apps.accounts.roles import RoleCode


def _validate_password_strength(value: str) -> str:
    """Run Django's configured password validators and raise a DRF error."""
    try:
        validate_password(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages))
    return value


class RoleBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["code", "name"]


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "code", "name", "description", "is_system"]


class PersonSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = Person
        fields = [
            "id",
            "first_name",
            "middle_name",
            "last_name",
            "full_name",
            "sex",
            "national_id",
            "date_of_birth",
            "phone",
            "email",
            "address",
        ]


class PersonProfileSerializer(serializers.ModelSerializer):
    """Read-only subset returned inside the current-user profile."""

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = Person
        fields = ["id", "full_name", "first_name", "last_name", "national_id", "phone", "email"]


class PersonSelfUpdateSerializer(serializers.ModelSerializer):
    """Contact details an account holder may change about their own person."""

    class Meta:
        model = Person
        fields = ["phone", "email", "address"]


class UserProfileSerializer(serializers.ModelSerializer):
    """The current-user profile (``GET /api/auth/me/``)."""

    full_name = serializers.CharField(read_only=True)
    role = RoleBriefSerializer(read_only=True)
    person = PersonProfileSerializer(read_only=True)

    class Meta:
        model = UserAccount
        fields = [
            "id",
            "email",
            "full_name",
            "is_active",
            "is_staff",
            "is_superuser",
            "role",
            "person",
        ]


class UserAccountSerializer(serializers.ModelSerializer):
    """Administrator-facing representation of an account."""

    full_name = serializers.CharField(read_only=True)
    role = RoleBriefSerializer(read_only=True)
    person = PersonProfileSerializer(read_only=True)

    class Meta:
        model = UserAccount
        fields = [
            "id",
            "email",
            "full_name",
            "is_active",
            "is_staff",
            "role",
            "person",
            "date_joined",
        ]


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value: str) -> str:
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value: str) -> str:
        return _validate_password_strength(value)


class SetPasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_new_password(self, value: str) -> str:
        return _validate_password_strength(value)


class UserCreateSerializer(serializers.Serializer):
    """Link a new staff ``UserAccount`` to an **existing** ``Person``.

    Person records are created separately via ``POST /api/people/``; this
    serializer never creates a ``Person``. ``person_id`` is required and must
    reference a ``Person`` that is not already linked to another account.
    """

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    person_id = serializers.PrimaryKeyRelatedField(
        queryset=Person.objects.all(),
        source="person",
        error_messages={
            "required": "person_id is required.",
            "does_not_exist": "No person exists with the given person_id.",
            "incorrect_type": "person_id must be an integer.",
        },
    )
    role_code = serializers.ChoiceField(choices=RoleCode.choices)

    def validate_email(self, value: str) -> str:
        value = value.strip().lower()
        if UserAccount.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_password(self, value: str) -> str:
        return _validate_password_strength(value)

    def validate(self, attrs: dict) -> dict:
        # ``UserAccount.person`` is a OneToOneField, so a Person may back at most
        # one account. Surface that as a clean 400 instead of a DB IntegrityError.
        if UserAccount.objects.filter(person=attrs["person"]).exists():
            raise serializers.ValidationError(
                {"person_id": "This person is already linked to an account."}
            )
        return attrs

    @transaction.atomic
    def create(self, validated_data: dict) -> UserAccount:
        role = Role.objects.get(code=validated_data["role_code"])
        return UserAccount.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            person=validated_data["person"],
            role=role,
        )


class UserUpdateSerializer(serializers.Serializer):
    """Administrator edit of safe account fields (email and role)."""

    email = serializers.EmailField(required=False)
    role_code = serializers.ChoiceField(choices=RoleCode.choices, required=False)

    def validate_email(self, value: str) -> str:
        value = value.strip().lower()
        qs = UserAccount.objects.filter(email__iexact=value).exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    @transaction.atomic
    def update(self, instance: UserAccount, validated_data: dict) -> UserAccount:
        if "email" in validated_data:
            instance.email = validated_data["email"]
        if "role_code" in validated_data:
            instance.role = Role.objects.get(code=validated_data["role_code"])
        instance.save()
        return instance
