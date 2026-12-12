"""Document requirements, stored supporting files and their association with
applications.

Files are written through the ``private`` storage backend and are never exposed
through a public URL.
"""

import hashlib

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel
from apps.common.storage import private_storage


class DocumentRequirement(TimeStampedModel):
    """A document an application is expected to provide.

    ``application_type`` is optional: a NULL value means the requirement applies
    to every application type. The exact set of requirements is an operational
    decision and must be configured by the administrator.
    """

    name = models.CharField(max_length=255)
    code = models.CharField(max_length=64, unique=True)
    application_type = models.ForeignKey(
        "applications.ApplicationType",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="document_requirements",
    )
    is_mandatory = models.BooleanField(default=True)
    requires_original_verification = models.BooleanField(
        default=False,
        help_text="The original must be brought to the office for physical verification.",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class SupportingDocument(TimeStampedModel):
    """A stored file that supports one or more applications."""

    file = models.FileField(
        upload_to="supporting_documents/%Y/%m/",
        storage=private_storage,
        max_length=1024,
    )
    title = models.CharField(max_length=255, blank=True)
    original_filename = models.CharField(max_length=255, blank=True)
    content_type = models.CharField(max_length=128, blank=True)
    size_bytes = models.PositiveBigIntegerField(null=True, blank=True)
    checksum_sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="uploaded_supporting_documents",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title or self.original_filename or self.file.name

    def save(self, *args, **kwargs):
        # Populate size / checksum once, from the stored file, without blocking
        # on very large files (checksum is skipped if already present).
        if self.file and not self.size_bytes:
            try:
                self.size_bytes = self.file.size
            except (OSError, ValueError):
                pass
        if self.file and not self.checksum_sha256:
            self.checksum_sha256 = self._compute_checksum()
        super().save(*args, **kwargs)

    def _compute_checksum(self) -> str:
        digest = hashlib.sha256()
        try:
            self.file.seek(0)
            for chunk in self.file.chunks():
                digest.update(chunk)
            self.file.seek(0)
        except (OSError, ValueError):
            return ""
        return digest.hexdigest()


class DocumentVerificationStatus(models.TextChoices):
    PENDING = "PENDING", "Pending verification"
    VERIFIED = "VERIFIED", "Verified"
    REJECTED = "REJECTED", "Rejected"


class ApplicationDocument(TimeStampedModel):
    """Association between an application, a stored file and a requirement."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="documents",
    )
    supporting_document = models.ForeignKey(
        SupportingDocument,
        on_delete=models.PROTECT,
        related_name="application_documents",
    )
    document_requirement = models.ForeignKey(
        DocumentRequirement,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="application_documents",
    )
    verification_status = models.CharField(
        max_length=16,
        choices=DocumentVerificationStatus.choices,
        default=DocumentVerificationStatus.PENDING,
    )
    original_seen = models.BooleanField(
        default=False,
        help_text="Set once the applicant has presented the original at the office.",
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verified_application_documents",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["application", "created_at"]
        indexes = [
            models.Index(fields=["application", "verification_status"], name="appdoc_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.supporting_document} → {self.application}"
