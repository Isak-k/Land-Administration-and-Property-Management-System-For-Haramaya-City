"""Application core: types, applications, participants and representatives.

The primary applicant is represented by an ``ApplicationParticipant`` with the
``APPLICANT`` role; there is no separate applicant FK because an application may
involve several people (joint applicants, representatives, witnesses).
"""

from functools import partial

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel
from apps.common.references import generate_reference


class ApplicationStatus(models.TextChoices):
    """Lifecycle states of an application.

    The authoritative transitions and the actors allowed to perform them are
    workflow rules confirmed in a later phase; these states simply name the
    stages described in the approved domain workflow.
    """

    DRAFT = "DRAFT", "Draft"
    SUBMITTED = "SUBMITTED", "Submitted"
    UNDER_REVIEW = "UNDER_REVIEW", "Under review"
    RETURNED_FOR_CORRECTION = "RETURNED_FOR_CORRECTION", "Returned for correction"
    ACCEPTED = "ACCEPTED", "Accepted"
    REJECTED = "REJECTED", "Rejected"
    SURVEY_REQUIRED = "SURVEY_REQUIRED", "Survey required"
    SURVEY_SUBMITTED = "SURVEY_SUBMITTED", "Survey submitted"
    SUBMITTED_TO_CENTRAL = "SUBMITTED_TO_CENTRAL", "Submitted to central authority"
    CERTIFICATE_RECEIVED = "CERTIFICATE_RECEIVED", "Certificate received"
    COMPLETED = "COMPLETED", "Completed"
    WITHDRAWN = "WITHDRAWN", "Withdrawn"


class ApplicationChannel(models.TextChoices):
    ONLINE = "ONLINE", "Online (applicant submitted)"
    WALK_IN = "WALK_IN", "Walk-in (assisted at the office)"


class ApplicationType(TimeStampedModel):
    """Configurable catalogue of application types."""

    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    requires_survey = models.BooleanField(
        default=False,
        help_text="Configurable flag indicating that this type generally requires a field survey.",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Application(TimeStampedModel):
    """A land administration request submitted by or for an applicant."""

    reference_number = models.CharField(
        max_length=32,
        unique=True,
        editable=False,
        default=partial(generate_reference, "APP"),
    )
    application_type = models.ForeignKey(
        ApplicationType,
        on_delete=models.PROTECT,
        related_name="applications",
    )
    channel = models.CharField(
        max_length=16,
        choices=ApplicationChannel.choices,
        default=ApplicationChannel.WALK_IN,
    )
    status = models.CharField(
        max_length=32,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.DRAFT,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="applications_created",
        help_text="Staff member who registered the application (for walk-ins).",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    decision_reason = models.TextField(
        blank=True,
        help_text="Reason recorded when an application is rejected or returned.",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["application_type", "status"], name="app_type_status_idx"),
        ]

    def __str__(self) -> str:
        return self.reference_number


class ParticipantRole(models.TextChoices):
    APPLICANT = "APPLICANT", "Applicant"
    JOINT_APPLICANT = "JOINT_APPLICANT", "Joint applicant"
    REPRESENTATIVE = "REPRESENTATIVE", "Representative"
    WITNESS = "WITNESS", "Witness"
    OTHER = "OTHER", "Other"


class ApplicationParticipant(TimeStampedModel):
    """Bridge linking people to an application with a role."""

    application = models.ForeignKey(
        Application,
        on_delete=models.PROTECT,
        related_name="participants",
    )
    person = models.ForeignKey(
        "accounts.Person",
        on_delete=models.PROTECT,
        related_name="application_participations",
    )
    participant_role = models.CharField(
        max_length=32,
        choices=ParticipantRole.choices,
        default=ParticipantRole.APPLICANT,
    )
    is_primary = models.BooleanField(
        default=False,
        help_text="Marks the primary applicant for the application.",
    )
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["application", "participant_role"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "person", "participant_role"],
                name="uniq_application_participant",
            ),
            models.UniqueConstraint(
                fields=["application"],
                condition=models.Q(is_primary=True),
                name="uniq_primary_participant_per_application",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.person} ({self.get_participant_role_display()})"


class AuthorizedRepresentative(TimeStampedModel):
    """A person authorized to act on behalf of an applicant for an application."""

    application = models.ForeignKey(
        Application,
        on_delete=models.PROTECT,
        related_name="representatives",
    )
    person = models.ForeignKey(
        "accounts.Person",
        on_delete=models.PROTECT,
        related_name="representations",
    )
    relationship_type = models.CharField(
        max_length=100,
        blank=True,
        help_text="Free-text relationship to the applicant (for example, lawyer or relative).",
    )
    authorization_reference = models.CharField(
        max_length=128,
        blank=True,
        help_text="Reference to the power-of-attorney / authorization document.",
    )
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["application", "person"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "person"],
                name="uniq_application_representative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.person} → {self.application}"
