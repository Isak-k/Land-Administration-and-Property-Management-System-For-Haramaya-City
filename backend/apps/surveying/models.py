"""Field-survey workflow and GIS deliverables.

Survey data is processed by the surveyor in external GIS software (for example
QGIS) and only compatible exported files are uploaded here. The backend stores
and references those files; it does not perform the survey processing.
"""

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel
from apps.common.storage import private_storage


class SurveyTaskStatus(models.TextChoices):
    ASSIGNED = "ASSIGNED", "Assigned"
    IN_PROGRESS = "IN_PROGRESS", "In progress"
    SUBMITTED = "SUBMITTED", "Submitted"
    RETURNED_FOR_CORRECTION = "RETURNED_FOR_CORRECTION", "Returned for correction"
    APPROVED = "APPROVED", "Approved"
    CANCELLED = "CANCELLED", "Cancelled"


class SurveyTask(TimeStampedModel):
    """A field survey assigned to a surveyor for an application."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="survey_tasks",
    )
    assigned_surveyor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="survey_tasks_assigned",
    )
    scheduled_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=32,
        choices=SurveyTaskStatus.choices,
        default=SurveyTaskStatus.ASSIGNED,
        db_index=True,
    )
    instructions = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="survey_tasks_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["application", "status"], name="surveytask_app_status_idx")]

    def __str__(self) -> str:
        return f"Survey for {self.application}"


class GISFileType(models.TextChoices):
    GEOJSON = "GEOJSON", "GeoJSON"
    SHAPEFILE_ZIP = "SHAPEFILE_ZIP", "Zipped shapefile"
    KML = "KML", "KML"
    GEOTIFF = "GEOTIFF", "GeoTIFF"
    PDF = "PDF", "PDF report"
    CSV = "CSV", "CSV"
    OTHER = "OTHER", "Other"


class GISFile(TimeStampedModel):
    """An uploaded GIS file / report linked to a survey task and/or parcel.

    Files are private and only accessible to authorized office employees.
    """

    survey_task = models.ForeignKey(
        SurveyTask,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="gis_files",
    )
    land_parcel = models.ForeignKey(
        "land.LandParcel",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="gis_files",
    )
    file = models.FileField(
        upload_to="gis_files/%Y/%m/",
        storage=private_storage,
        max_length=1024,
    )
    file_type = models.CharField(
        max_length=32,
        choices=GISFileType.choices,
        default=GISFileType.OTHER,
    )
    original_filename = models.CharField(max_length=255, blank=True)
    checksum_sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="gis_files_uploaded",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(survey_task__isnull=False) | models.Q(land_parcel__isnull=False),
                name="gis_file_has_owner",
            ),
        ]

    def __str__(self) -> str:
        return self.original_filename or self.file.name
