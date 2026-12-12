"""Official certificates returned by the central authority, and local delivery.

This office does not generate official certificates. Rows are created only
when a certificate (or a scanned copy of one) has been received from the
authority. There is no public verification endpoint.
"""

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel
from apps.common.storage import private_storage


class CertificateStatus(models.TextChoices):
    RECEIVED = "RECEIVED", "Received from central authority"
    ISSUANCE_AUTHORIZED = "ISSUANCE_AUTHORIZED", "Issuance authorized"
    PRINTED = "PRINTED", "Printed"
    DELIVERED = "DELIVERED", "Delivered"
    VOID = "VOID", "Void / replaced"


class Certificate(TimeStampedModel):
    """An official certificate linked to an application and a parcel."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="certificates",
    )
    land_parcel = models.ForeignKey(
        "land.LandParcel",
        on_delete=models.PROTECT,
        related_name="certificates",
    )
    official_certificate_number = models.CharField(
        max_length=128,
        unique=True,
        null=True,
        blank=True,
        help_text="Number assigned by the central authority. Never generated locally.",
    )
    status = models.CharField(
        max_length=32,
        choices=CertificateStatus.choices,
        default=CertificateStatus.RECEIVED,
        db_index=True,
    )
    received_at = models.DateTimeField(null=True, blank=True)
    received_file = models.FileField(
        upload_to="certificates/received/%Y/%m/",
        storage=private_storage,
        max_length=1024,
        null=True,
        blank=True,
    )
    issuance_authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="certificates_authorized",
    )
    issuance_authorized_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.official_certificate_number or f"Certificate for {self.application}"


class CertificateDelivery(TimeStampedModel):
    """Physical issuance and delivery of a certificate at the office."""

    certificate = models.ForeignKey(
        Certificate,
        on_delete=models.PROTECT,
        related_name="deliveries",
    )
    printed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="certificates_printed",
    )
    printed_at = models.DateTimeField(null=True, blank=True)
    stamped_and_signed_at = models.DateTimeField(null=True, blank=True)
    signed_copy = models.FileField(
        upload_to="certificates/signed/%Y/%m/",
        storage=private_storage,
        max_length=1024,
        null=True,
        blank=True,
        help_text="Scan of the stamped and signed certificate. Private storage only.",
    )
    delivered_to = models.ForeignKey(
        "accounts.Person",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="certificate_deliveries",
    )
    delivered_at = models.DateTimeField(null=True, blank=True)
    delivery_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "certificate delivery"
        verbose_name_plural = "certificate deliveries"

    def __str__(self) -> str:
        return f"Delivery of {self.certificate}"
