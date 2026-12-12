"""Records of packages sent to the central authority and correction requests.

The Haramaya system does not register land, assign official Land IDs or
generate official certificates. Those remain the central authority's
responsibility. Rows here are local audit of an exchange attempt.
"""

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class CentralSubmissionStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft package"
    READY_FOR_MANUAL_EXCHANGE = "READY_FOR_MANUAL_EXCHANGE", "Ready for manual/file exchange"
    SUBMITTED = "SUBMITTED", "Submitted"
    ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged by central authority"
    RETURNED = "RETURNED", "Returned for correction"
    CONFIRMED = "CONFIRMED", "Confirmed"
    FAILED = "FAILED", "Failed / rejected by exchange"


class CentralSubmission(TimeStampedModel):
    """A package of approved local information prepared for the central authority."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="central_submissions",
    )
    status = models.CharField(
        max_length=32,
        choices=CentralSubmissionStatus.choices,
        default=CentralSubmissionStatus.DRAFT,
        db_index=True,
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="central_submissions",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    # Local tracking of an exchange, not an official Land ID or certificate number.
    exchange_reference = models.CharField(max_length=128, blank=True)
    payload_snapshot = models.JSONField(
        default=dict,
        blank=True,
        help_text="Snapshot of what was prepared for exchange. Not an official register.",
    )
    response_snapshot = models.JSONField(
        default=dict,
        blank=True,
        help_text="Whatever the authority returned, stored verbatim. Empty for manual exchange.",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Central submission for {self.application} ({self.status})"


class CorrectionRequestStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    ADDRESSED = "ADDRESSED", "Addressed locally"
    CLOSED = "CLOSED", "Closed"


class CorrectionRequest(TimeStampedModel):
    """A correction demanded by the central authority on a submission."""

    central_submission = models.ForeignKey(
        CentralSubmission,
        on_delete=models.PROTECT,
        related_name="correction_requests",
    )
    description = models.TextField()
    status = models.CharField(
        max_length=16,
        choices=CorrectionRequestStatus.choices,
        default=CorrectionRequestStatus.OPEN,
    )
    raised_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Correction on {self.central_submission}"
