"""Abstract base models and shared lookup entities."""

from django.db import models


class TimeStampedModel(models.Model):
    """Adds ``created_at`` / ``updated_at`` audit timestamps to a model."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class CategoryType(models.TextChoices):
    """High-level grouping for :class:`Category` values.

    The authoritative set of category types is an operational decision that must
    be confirmed with the authority; this list is intentionally small and can be
    extended through a migration without changing the schema.
    """

    PARCEL = "PARCEL", "Parcel"
    BUILDING = "BUILDING", "Building"
    DOCUMENT = "DOCUMENT", "Document"
    APPLICATION = "APPLICATION", "Application"
    OTHER = "OTHER", "Other"


class Category(TimeStampedModel):
    """Configurable lookup value used across the system.

    Per the approved data model, ``Category`` is a generic, typed lookup. It is
    deliberately *not* linked to ``LandParcel`` as a land-use reference, because
    that relationship has not been approved.
    """

    category_type = models.CharField(
        max_length=32,
        choices=CategoryType.choices,
        db_index=True,
    )
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category_type", "name"]
        verbose_name = "category"
        verbose_name_plural = "categories"
        constraints = [
            models.UniqueConstraint(
                fields=["category_type", "code"],
                name="uniq_category_type_code",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_category_type_display()}: {self.name}"
