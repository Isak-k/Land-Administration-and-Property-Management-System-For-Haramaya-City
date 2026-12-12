"""Land parcels, ownership, buildings and parcel history.

Official Land IDs, official ownership changes and approved boundary changes
become effective only after confirmation by the central authority. This app
stores local working records and the history needed to reconstruct how a
confirmed parcel was produced (transfer, subdivision, merger).
"""

from django.conf import settings
from django.contrib.gis.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import Q

from apps.common.models import TimeStampedModel


class ParcelRecordStatus(models.TextChoices):
    """Local lifecycle of a parcel *record*.

    These are operational states of this system. They are not official legal
    statuses assigned by the central authority.
    """

    DRAFT = "DRAFT", "Draft (local working record)"
    PENDING_CENTRAL = "PENDING_CENTRAL", "Awaiting central confirmation"
    CONFIRMED = "CONFIRMED", "Confirmed by central authority"
    SUPERSEDED = "SUPERSEDED", "Superseded by a later confirmed record"


class LandParcel(TimeStampedModel):
    """A land parcel as known to the Haramaya office.

    Geometry uses the SRID configured as ``PARCEL_GEOMETRY_SRID`` (default
    EPSG:4326 / WGS 84). That default is an explicit, interoperable choice —
    **not** a claim that it is the official local CRS. The authoritative CRS
    for survey and legal work must be confirmed with the authority.
    """

    local_reference = models.CharField(
        max_length=64,
        unique=True,
        help_text="Internal working reference. Not an official Land ID.",
    )
    official_land_id = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        help_text=(
            "Official parcel identifier assigned by the central authority. "
            "Never generated locally."
        ),
    )
    geometry = models.PolygonField(
        srid=settings.PARCEL_GEOMETRY_SRID,
        null=True,
        blank=True,
        help_text="Parcel boundary in the configured SRID. Confirm the official CRS before production.",
    )
    recorded_area_sqm = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    status = models.CharField(
        max_length=32,
        choices=ParcelRecordStatus.choices,
        default=ParcelRecordStatus.DRAFT,
    )
    confirmed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the central authority confirmed this record.",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "land parcel"
        verbose_name_plural = "land parcels"
        indexes = [
            models.Index(fields=["status"], name="parcel_status_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(recorded_area_sqm__isnull=True) | Q(recorded_area_sqm__gte=0),
                name="parcel_area_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return self.official_land_id or self.local_reference


class ApplicationParcel(TimeStampedModel):
    """Bridge between an application and one or more parcels."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="application_parcels",
    )
    land_parcel = models.ForeignKey(
        LandParcel,
        on_delete=models.PROTECT,
        related_name="application_parcels",
    )
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["application", "land_parcel"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "land_parcel"],
                name="uniq_application_parcel",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.application} ↔ {self.land_parcel}"


class ParcelOwnership(TimeStampedModel):
    """Ownership share of a person on a parcel.

    Joint owners are represented as multiple rows. There is no ``is_current``
    flag: superseded parcels remain in history and current ownership is the
    set of rows on the currently confirmed parcel.

    Per-row share is constrained to (0, 100]. Whether shares on a parcel must
    sum to 100 is an operational rule to be confirmed and enforced in a later
    workflow phase.
    """

    land_parcel = models.ForeignKey(
        LandParcel,
        on_delete=models.PROTECT,
        related_name="ownerships",
    )
    person = models.ForeignKey(
        "accounts.Person",
        on_delete=models.PROTECT,
        related_name="parcel_ownerships",
    )
    ownership_share_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0.01), MaxValueValidator(100)],
    )
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["land_parcel", "person"]
        verbose_name = "parcel ownership"
        verbose_name_plural = "parcel ownerships"
        constraints = [
            models.UniqueConstraint(
                fields=["land_parcel", "person"],
                name="uniq_parcel_owner",
            ),
            models.CheckConstraint(
                condition=Q(ownership_share_percent__gt=0) & Q(ownership_share_percent__lte=100),
                name="ownership_share_percent_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.person} — {self.ownership_share_percent}% of {self.land_parcel}"


class Building(TimeStampedModel):
    """A building standing on a land parcel.

    Buildings are separate from parcels and always linked to one parcel.
    """

    land_parcel = models.ForeignKey(
        LandParcel,
        on_delete=models.PROTECT,
        related_name="buildings",
    )
    local_reference = models.CharField(max_length=64, blank=True)
    name = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    number_of_floors = models.PositiveIntegerField(null=True, blank=True)
    footprint_geometry = models.PolygonField(
        srid=settings.PARCEL_GEOMETRY_SRID,
        null=True,
        blank=True,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["land_parcel", "name"]

    def __str__(self) -> str:
        return self.name or self.local_reference or f"Building on {self.land_parcel}"


class ParcelRelationshipType(models.TextChoices):
    TRANSFER = "TRANSFER", "Full transfer (Land ID retained after confirmation)"
    SUBDIVISION = "SUBDIVISION", "Subdivision / partial transfer"
    MERGER = "MERGER", "Merger"


class ParcelRelationship(TimeStampedModel):
    """Preserves source/result parcel history for transfer, subdivision and merging."""

    source_parcel = models.ForeignKey(
        LandParcel,
        on_delete=models.PROTECT,
        related_name="outgoing_relationships",
    )
    result_parcel = models.ForeignKey(
        LandParcel,
        on_delete=models.PROTECT,
        related_name="incoming_relationships",
    )
    relationship_type = models.CharField(
        max_length=32,
        choices=ParcelRelationshipType.choices,
    )
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="parcel_relationships",
    )
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(source_parcel=models.F("result_parcel")),
                name="parcel_relationship_distinct_parcels",
            ),
            models.UniqueConstraint(
                fields=["source_parcel", "result_parcel", "relationship_type"],
                name="uniq_parcel_relationship",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.source_parcel} → {self.result_parcel} ({self.relationship_type})"

    def clean(self) -> None:
        super().clean()
        if self.source_parcel_id and self.result_parcel_id and self.source_parcel_id == self.result_parcel_id:
            raise ValidationError("Source and result parcels must be different.")


class ParcelBoundaryReference(TimeStampedModel):
    """Links a parcel to a neighbouring parcel or a textual/survey reference."""

    land_parcel = models.ForeignKey(
        LandParcel,
        on_delete=models.PROTECT,
        related_name="boundary_references",
    )
    neighboring_parcel = models.ForeignKey(
        LandParcel,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="referenced_as_neighbor",
    )
    direction_or_side = models.CharField(max_length=64, blank=True)
    reference_description = models.TextField(blank=True)

    class Meta:
        ordering = ["land_parcel"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(land_parcel=models.F("neighboring_parcel")),
                name="boundary_ref_not_self",
            ),
        ]

    def __str__(self) -> str:
        neighbor = self.neighboring_parcel or self.reference_description or "unspecified"
        return f"{self.land_parcel} bounds {neighbor}"

    def clean(self) -> None:
        super().clean()
        if self.land_parcel_id and self.neighboring_parcel_id and self.land_parcel_id == self.neighboring_parcel_id:
            raise ValidationError("A parcel cannot be its own neighbour.")
        if not self.neighboring_parcel_id and not self.reference_description:
            raise ValidationError("Provide a neighbouring parcel or a reference description.")
