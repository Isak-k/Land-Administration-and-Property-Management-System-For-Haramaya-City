"""Serializers for the document management API.

The supporting file is written through the project's private storage backend;
its public URL is never serialized. Documents are always reached through the
authorization-checked download action instead (see ``apps.documents.views``).
"""

from __future__ import annotations

import hashlib
import os

from django.urls import reverse
from rest_framework import serializers

from apps.applications.models import ApplicationType
from apps.documents.models import (
    ApplicationDocument,
    DocumentRequirement,
    SupportingDocument,
)

# --- File validation -----------------------------------------------------------
#
# The existing model defines no size or type limits. These conservative,
# per-deployment limits are applied at the API boundary and are the only place
# document files are validated; they should be confirmed with the authority.
MAX_DOCUMENT_SIZE_BYTES = 10 * 1024 * 1024  # 10 MiB
ALLOWED_DOCUMENT_EXTENSIONS = frozenset(
    {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".doc", ".docx"}
)


class DocumentRequirementSerializer(serializers.ModelSerializer):
    """A configurable document an application is expected to provide."""

    application_type = serializers.PrimaryKeyRelatedField(
        queryset=ApplicationType.objects.all(),
        required=False,
        allow_null=True,
        help_text="Null means the requirement applies to every application type.",
    )
    application_type_name = serializers.SerializerMethodField()

    class Meta:
        model = DocumentRequirement
        fields = [
            "id",
            "name",
            "code",
            "application_type",
            "application_type_name",
            "is_mandatory",
            "requires_original_verification",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_application_type_name(self, obj: DocumentRequirement) -> str | None:
        return obj.application_type.name if obj.application_type_id else None


class ApplicationDocumentSerializer(serializers.ModelSerializer):
    """Read representation of a stored document linked to an application."""

    application = serializers.PrimaryKeyRelatedField(read_only=True)
    application_reference = serializers.SerializerMethodField()
    supporting_document = serializers.PrimaryKeyRelatedField(read_only=True)
    document_requirement = serializers.PrimaryKeyRelatedField(read_only=True)
    requirement_name = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    original_filename = serializers.SerializerMethodField()
    content_type = serializers.SerializerMethodField()
    size_bytes = serializers.SerializerMethodField()
    checksum_sha256 = serializers.SerializerMethodField()
    verification_status_display = serializers.CharField(
        source="get_verification_status_display", read_only=True
    )
    verified_by = serializers.PrimaryKeyRelatedField(read_only=True)
    verified_by_name = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = ApplicationDocument
        fields = [
            "id",
            "application",
            "application_reference",
            "supporting_document",
            "document_requirement",
            "requirement_name",
            "title",
            "original_filename",
            "content_type",
            "size_bytes",
            "checksum_sha256",
            "verification_status",
            "verification_status_display",
            "original_seen",
            "verified_by",
            "verified_by_name",
            "verified_at",
            "remarks",
            "download_url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def _supporting(self, obj: ApplicationDocument) -> SupportingDocument:
        return obj.supporting_document

    def get_application_reference(self, obj: ApplicationDocument) -> str:
        return obj.application.reference_number

    def get_requirement_name(self, obj: ApplicationDocument) -> str | None:
        return obj.document_requirement.name if obj.document_requirement_id else None

    def get_title(self, obj: ApplicationDocument) -> str:
        return self._supporting(obj).title

    def get_original_filename(self, obj: ApplicationDocument) -> str:
        return self._supporting(obj).original_filename

    def get_content_type(self, obj: ApplicationDocument) -> str:
        return self._supporting(obj).content_type

    def get_size_bytes(self, obj: ApplicationDocument):
        return self._supporting(obj).size_bytes

    def get_checksum_sha256(self, obj: ApplicationDocument) -> str:
        return self._supporting(obj).checksum_sha256

    def get_verified_by_name(self, obj: ApplicationDocument) -> str | None:
        return obj.verified_by.full_name if obj.verified_by_id else None

    def get_download_url(self, obj: ApplicationDocument) -> str:
        # A server route that re-checks authorization; never a public file URL.
        return reverse("document-download", args=[obj.pk])


def _sha256(uploaded_file) -> str:
    digest = hashlib.sha256()
    for chunk in uploaded_file.chunks():
        digest.update(chunk)
    uploaded_file.seek(0)
    return digest.hexdigest()


class ApplicationDocumentCreateSerializer(serializers.Serializer):
    """Upload a new supporting file and link it to an application.

    The uploader, checksum and size are all derived server-side. Any actor
    identity, application ownership or verification value supplied by the
    client is ignored.

    ``application`` is intentionally a plain integer rather than a related
    field: the view resolves it against an ownership-aware queryset so a
    caller cannot tell a nonexistent application id apart from one that
    belongs to another applicant (both are answered with ``404``). The
    requirement/application-type match and the duplicate-file check also run
    in the view, the latter while holding a row lock.
    """

    application = serializers.IntegerField(min_value=1)
    document_requirement = serializers.PrimaryKeyRelatedField(
        queryset=DocumentRequirement.objects.all(),
        required=False,
        allow_null=True,
    )
    title = serializers.CharField(required=False, allow_blank=True, default="")
    file = serializers.FileField()

    def validate_file(self, value):
        name = getattr(value, "name", "") or ""
        extension = os.path.splitext(name)[1].lower()
        if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
            raise serializers.ValidationError(
                "Unsupported file type. Allowed types: "
                + ", ".join(sorted(ALLOWED_DOCUMENT_EXTENSIONS))
                + "."
            )
        size = getattr(value, "size", None)
        if not size:
            raise serializers.ValidationError("The uploaded file is empty.")
        if size > MAX_DOCUMENT_SIZE_BYTES:
            raise serializers.ValidationError(
                f"File exceeds the maximum allowed size of "
                f"{MAX_DOCUMENT_SIZE_BYTES // (1024 * 1024)} MiB."
            )
        return value

    def validate_document_requirement(self, value):
        # A deactivated requirement is retired from the catalogue; no new file
        # may be filed against it (existing links are unaffected).
        if value is not None and not value.is_active:
            raise serializers.ValidationError(
                "This document requirement is inactive."
            )
        return value

    def validate(self, attrs: dict) -> dict:
        # Checksum is computed once here; the view reuses ``checksum`` for both
        # the locked duplicate check and the stored record.
        attrs["checksum"] = _sha256(attrs["file"])
        return attrs


class ApplicationDocumentVerifySerializer(serializers.Serializer):
    """Validated payload for the ``verify`` action.

    Only ``original_seen`` is accepted; ``verified_by`` and ``verified_at`` are
    always stamped server-side and any client-supplied value is ignored.
    ``original_seen`` is parsed with a real ``BooleanField`` so that JSON
    ``false`` and form-encoded ``"false"`` (and ``"0"``/``"off"``/``"no"``)
    are all stored as ``False``, while a junk value is rejected with ``400``.
    """

    original_seen = serializers.BooleanField(required=False)


class ApplicationDocumentUpdateSerializer(serializers.ModelSerializer):
    """Editable document metadata (verification state changes via actions)."""

    class Meta:
        model = ApplicationDocument
        fields = ["remarks", "original_seen"]
