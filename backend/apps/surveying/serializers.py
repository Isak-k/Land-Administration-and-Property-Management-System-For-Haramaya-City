"""Serializers for the survey management API.

Survey tasks are created and managed by the office; the actor's role, the
assignment and the audit fields are all decided server-side. Nothing here trusts
a client-supplied identity, assignment, status or timestamp — ``status``,
``submitted_at``, ``reviewed_by`` and ``reviewed_at`` are never writable.

Two read representations exist so the applicant-facing shape can never leak
internal instructions or reviewer remarks by accident.
"""

from __future__ import annotations

import hashlib
import os

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import serializers

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.models import Application
from apps.land.models import LandParcel
from apps.surveying.models import GISFile, GISFileType, SurveyTask

User = get_user_model()


def ensure_surveyor(user):
    """Reject an assignee that does not hold the ``CADASTRAL_SURVEYOR`` role."""
    if user is None:
        return user
    if get_role_code(user) != RoleCode.CADASTRAL_SURVEYOR:
        raise serializers.ValidationError(
            "The assigned user must hold the CADASTRAL_SURVEYOR role."
        )
    return user


class SurveyTaskSerializer(serializers.ModelSerializer):
    """Full internal representation for office staff.

    Every field is read-only here; lifecycle changes go through the workflow
    service (and its future action endpoints), never through a PATCH.
    """

    application_reference = serializers.CharField(
        source="application.reference_number", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )
    assigned_surveyor_name = serializers.SerializerMethodField()
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = SurveyTask
        fields = [
            "id",
            "application",
            "application_reference",
            "assigned_surveyor",
            "assigned_surveyor_name",
            "scheduled_date",
            "status",
            "status_display",
            "instructions",
            "submitted_at",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "review_remarks",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_assigned_surveyor_name(self, obj: SurveyTask) -> str | None:
        return obj.assigned_surveyor.full_name if obj.assigned_surveyor_id else None

    def get_reviewed_by_name(self, obj: SurveyTask) -> str | None:
        return obj.reviewed_by.full_name if obj.reviewed_by_id else None


class ApplicantSurveyTaskSerializer(serializers.ModelSerializer):
    """Restricted representation: basic status and safe scheduling only.

    Deliberately excludes ``instructions``, ``review_remarks``, the reviewer
    identity/timestamps, ``submitted_at`` and the assigned surveyor's identity.
    """

    application_reference = serializers.CharField(
        source="application.reference_number", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )

    class Meta:
        model = SurveyTask
        fields = [
            "id",
            "application_reference",
            "status",
            "status_display",
            "scheduled_date",
        ]
        read_only_fields = fields


class SurveyTaskCreateSerializer(serializers.ModelSerializer):
    """Create payload for a new survey task.

    ``application`` is validated against the business rules (survey-required,
    not terminal, no active task) in the view, which holds a row lock; only the
    assignee's role is validated here.
    """

    application = serializers.PrimaryKeyRelatedField(
        queryset=Application.objects.all()
    )
    assigned_surveyor = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = SurveyTask
        fields = ["application", "assigned_surveyor", "scheduled_date", "instructions"]

    def validate_assigned_surveyor(self, value):
        return ensure_surveyor(value)


class SurveyTaskUpdateSerializer(serializers.ModelSerializer):
    """Editable survey metadata (schedule, instructions, reassignment).

    ``application``, ``status``, ``submitted_at``, ``reviewed_by`` and
    ``reviewed_at`` are intentionally absent, so any value supplied for them is
    ignored. Whether an edit is currently permitted (pre-submission, on a
    non-terminal application) is enforced by the view.
    """

    assigned_surveyor = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = SurveyTask
        fields = ["assigned_surveyor", "scheduled_date", "instructions"]

    def validate_assigned_surveyor(self, value):
        return ensure_surveyor(value)


# --- GIS files ----------------------------------------------------------------
#
# The ``GISFile`` model stores no size/type limits. These conservative,
# per-deployment limits are applied at the API boundary and are the only place
# GIS files are validated; the model's own fields are reused unchanged.
MAX_GIS_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MiB

# Legitimate GIS deliverables: vector/exchange, raster, CAD and report formats.
# An allow-list (never a deny-list) keeps executables and arbitrary extensions
# out by construction.
ALLOWED_GIS_EXTENSIONS = frozenset(
    {
        # Vector data and exchange formats (incl. shapefile sidecars).
        ".shp", ".shx", ".dbf", ".prj", ".cpg", ".sbn", ".sbx", ".qix",
        ".geojson", ".json", ".kml", ".kmz", ".gpx", ".gpkg", ".gml", ".fgb",
        ".tab", ".mif", ".mid",
        # Raster data.
        ".tif", ".tiff", ".gtiff", ".img", ".jp2", ".png", ".jpg", ".jpeg",
        # CAD.
        ".dwg", ".dxf",
        # Reports / tabular exchange.
        ".pdf", ".csv", ".txt", ".xlsx", ".xls",
        # Bundled archives (e.g. a zipped shapefile set).
        ".zip",
    }
)


def _sha256(uploaded_file) -> str:
    digest = hashlib.sha256()
    for chunk in uploaded_file.chunks():
        digest.update(chunk)
    uploaded_file.seek(0)
    return digest.hexdigest()


class GISFileSerializer(serializers.ModelSerializer):
    """Read representation of a private GIS deliverable.

    The stored file's own URL is never serialised; ``download_url`` points at
    the authorization-checked streaming endpoint instead. ``size_bytes`` is
    derived from storage (the model has no size field) and is best-effort.
    """

    file_type_display = serializers.CharField(
        source="get_file_type_display", read_only=True
    )
    uploaded_by_name = serializers.SerializerMethodField()
    size_bytes = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = GISFile
        fields = [
            "id",
            "survey_task",
            "land_parcel",
            "file_type",
            "file_type_display",
            "original_filename",
            "checksum_sha256",
            "size_bytes",
            "notes",
            "uploaded_by",
            "uploaded_by_name",
            "download_url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_uploaded_by_name(self, obj: GISFile) -> str | None:
        return obj.uploaded_by.full_name if obj.uploaded_by_id else None

    def get_size_bytes(self, obj: GISFile):
        try:
            return obj.file.size
        except (OSError, ValueError):
            return None

    def get_download_url(self, obj: GISFile) -> str | None:
        if obj.survey_task_id is None:
            return None
        return reverse("survey-file-download", args=[obj.survey_task_id, obj.pk])


class GISFileUploadSerializer(serializers.Serializer):
    """Upload payload for a new GIS file.

    The uploader, checksum, size, storage path and the owning survey task are
    all derived server-side (the task comes from the URL); any client-supplied
    identity, checksum or path is ignored. The target task, its permission
    checks, the parcel/application match and the duplicate-content check are all
    enforced in the view, the last while holding a row lock.
    """

    file = serializers.FileField()
    file_type = serializers.ChoiceField(
        choices=GISFileType.choices, required=False, default=GISFileType.OTHER
    )
    land_parcel = serializers.PrimaryKeyRelatedField(
        queryset=LandParcel.objects.all(), required=False, allow_null=True
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_file(self, value):
        name = getattr(value, "name", "") or ""
        extension = os.path.splitext(name)[1].lower()
        if extension not in ALLOWED_GIS_EXTENSIONS:
            raise serializers.ValidationError(
                "Unsupported file type. Allowed types: "
                + ", ".join(sorted(ALLOWED_GIS_EXTENSIONS))
                + "."
            )
        size = getattr(value, "size", None)
        if not size:
            raise serializers.ValidationError("The uploaded file is empty.")
        if size > MAX_GIS_FILE_SIZE_BYTES:
            raise serializers.ValidationError(
                f"File exceeds the maximum allowed size of "
                f"{MAX_GIS_FILE_SIZE_BYTES // (1024 * 1024)} MiB."
            )
        return value

    def validate(self, attrs: dict) -> dict:
        # Checksum is computed once here; the view reuses it for both the
        # locked duplicate check and the stored record.
        attrs["checksum"] = _sha256(attrs["file"])
        return attrs
