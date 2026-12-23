"""Serializers for the application management API."""

from __future__ import annotations

from rest_framework import serializers

from apps.accounts.models import Person, UserAccount
from apps.accounts.serializers import PersonProfileSerializer
from apps.applications.models import (
    Application,
    ApplicationChannel,
    ApplicationParticipant,
    ApplicationType,
    AuthorizedRepresentative,
    ParticipantRole,
)
from apps.audit.models import ActivityLog


class ApplicationTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationType
        fields = ["id", "name", "code", "description", "is_active", "requires_survey"]


class ApplicationTypeBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationType
        fields = ["id", "name", "code", "requires_survey"]


class _StaffBriefSerializer(serializers.ModelSerializer):
    """Read-only identity of the staff member who opened an application."""

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = UserAccount
        fields = ["id", "email", "full_name"]


class ApplicationParticipantSerializer(serializers.ModelSerializer):
    """A person attached to an application with a participant role."""

    person = serializers.PrimaryKeyRelatedField(queryset=Person.objects.all())
    person_detail = PersonProfileSerializer(source="person", read_only=True)

    class Meta:
        model = ApplicationParticipant
        fields = [
            "id",
            "person",
            "person_detail",
            "participant_role",
            "is_primary",
            "remarks",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs: dict) -> dict:
        application = self.context.get("application") or getattr(
            self.instance, "application", None
        )
        if application is None:
            return attrs

        person = attrs.get("person", getattr(self.instance, "person", None))
        role = attrs.get("participant_role")
        if role is None:
            role = (
                self.instance.participant_role
                if self.instance is not None
                else ParticipantRole.APPLICANT
            )
        is_primary = attrs.get("is_primary", getattr(self.instance, "is_primary", False))

        if person is not None:
            duplicate = ApplicationParticipant.objects.filter(
                application=application, person=person, participant_role=role
            )
            if self.instance is not None:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise serializers.ValidationError(
                    {"person": "This person already holds this role on the application."}
                )

        if is_primary:
            existing_primary = ApplicationParticipant.objects.filter(
                application=application, is_primary=True
            )
            if self.instance is not None:
                existing_primary = existing_primary.exclude(pk=self.instance.pk)
            if existing_primary.exists():
                raise serializers.ValidationError(
                    {"is_primary": "An application can have only one primary participant."}
                )
        return attrs


class AuthorizedRepresentativeSerializer(serializers.ModelSerializer):
    """A person authorized to act on behalf of an applicant."""

    person = serializers.PrimaryKeyRelatedField(queryset=Person.objects.all())
    person_detail = PersonProfileSerializer(source="person", read_only=True)

    class Meta:
        model = AuthorizedRepresentative
        fields = [
            "id",
            "person",
            "person_detail",
            "relationship_type",
            "authorization_reference",
            "remarks",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs: dict) -> dict:
        application = self.context.get("application") or getattr(
            self.instance, "application", None
        )
        if application is None:
            return attrs

        person = attrs.get("person", getattr(self.instance, "person", None))
        if person is not None:
            duplicate = AuthorizedRepresentative.objects.filter(
                application=application, person=person
            )
            if self.instance is not None:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise serializers.ValidationError(
                    {"person": "This person is already an authorized representative."}
                )
        return attrs


class ApplicationSerializer(serializers.ModelSerializer):
    """Read representation of an application and its related records."""

    application_type = ApplicationTypeBriefSerializer(read_only=True)
    created_by = _StaffBriefSerializer(read_only=True)
    participants = ApplicationParticipantSerializer(many=True, read_only=True)
    representatives = AuthorizedRepresentativeSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    channel_display = serializers.CharField(source="get_channel_display", read_only=True)

    class Meta:
        model = Application
        fields = [
            "id",
            "reference_number",
            "application_type",
            "channel",
            "channel_display",
            "status",
            "status_display",
            "created_by",
            "submitted_at",
            "decision_reason",
            "notes",
            "participants",
            "representatives",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ApplicationCreateSerializer(serializers.Serializer):
    """Input for opening an application.

    ``status``, ``created_by`` and the applicant's own participant row are
    derived server-side; ``channel`` is honoured only for office staff.
    """

    application_type = serializers.PrimaryKeyRelatedField(
        queryset=ApplicationType.objects.filter(is_active=True),
        error_messages={
            "does_not_exist": "No active application type exists with the given id.",
            "incorrect_type": "application_type must be an integer.",
        },
    )
    channel = serializers.ChoiceField(choices=ApplicationChannel.choices, required=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class ApplicationUpdateSerializer(serializers.ModelSerializer):
    """Editable fields while an application is still a draft."""

    application_type = serializers.PrimaryKeyRelatedField(
        queryset=ApplicationType.objects.filter(is_active=True),
        required=False,
        error_messages={
            "does_not_exist": "No active application type exists with the given id.",
        },
    )

    class Meta:
        model = Application
        fields = ["application_type", "notes"]


class ActivityLogSerializer(serializers.ModelSerializer):
    """Read-only view of an application's history entries."""

    actor_email = serializers.SerializerMethodField()
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = ActivityLog
        fields = [
            "id",
            "occurred_at",
            "action",
            "entity_type",
            "entity_id",
            "actor",
            "actor_email",
            "actor_name",
            "details",
        ]

    def get_actor_email(self, obj: ActivityLog) -> str | None:
        return obj.actor.email if obj.actor_id else None

    def get_actor_name(self, obj: ActivityLog) -> str | None:
        return obj.actor.full_name if obj.actor_id else None
