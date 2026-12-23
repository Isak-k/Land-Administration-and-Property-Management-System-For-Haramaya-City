"""Document management API: requirement catalogue and application documents.

Reference requirements are maintained by administrators. Supporting files are
uploaded against an application (the uploader, size and checksum are all derived
server-side), stored through the private storage backend, and reviewed through
the ``verify`` / ``reject`` lifecycle actions. Files are only ever streamed to a
client through the authorization-checked ``download`` action; a public file URL
is never produced.
"""

from __future__ import annotations

import os

from django.db import transaction
from django.http import FileResponse
from django.utils import timezone
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications.models import Application
from apps.applications.permissions import (
    APPLICANT_OWNER_ROLES,
    STAFF_ROLE_CODES,
    is_terminal,
)
from apps.audit.services import log_activity
from apps.documents.models import (
    ApplicationDocument,
    DocumentRequirement,
    DocumentVerificationStatus,
    SupportingDocument,
)
from apps.documents.permissions import (
    ApplicationDocumentPermission,
    DocumentRequirementPermission,
    can_upload_to,
)
from apps.documents.serializers import (
    ApplicationDocumentCreateSerializer,
    ApplicationDocumentSerializer,
    ApplicationDocumentUpdateSerializer,
    ApplicationDocumentVerifySerializer,
    DocumentRequirementSerializer,
)


class DocumentRequirementViewSet(viewsets.ModelViewSet):
    """Configurable document-requirement catalogue.

    Readable by any authenticated user; created, updated and deactivated by
    administrators only (deactivate via ``is_active=false`` rather than delete).
    """

    queryset = DocumentRequirement.objects.select_related("application_type")
    serializer_class = DocumentRequirementSerializer
    permission_classes = [IsAuthenticated, DocumentRequirementPermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "code"]
    ordering_fields = ["name", "code", "created_at"]
    ordering = ["name"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        queryset = super().get_queryset()
        application_type = self.request.query_params.get("application_type")
        if application_type:
            queryset = queryset.filter(application_type_id=application_type)
        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() in {"1", "true", "yes"})
        return queryset

    def perform_create(self, serializer):
        with transaction.atomic():
            requirement = serializer.save()
            log_activity(
                self.request.user,
                "document_requirement_created",
                "DocumentRequirement",
                entity_id=requirement.pk,
                details={
                    "code": requirement.code,
                    "application_type": requirement.application_type_id,
                    "is_active": requirement.is_active,
                },
            )

    def perform_update(self, serializer):
        with transaction.atomic():
            requirement = serializer.save()
            log_activity(
                self.request.user,
                "document_requirement_updated",
                "DocumentRequirement",
                entity_id=requirement.pk,
                details={
                    "code": requirement.code,
                    "application_type": requirement.application_type_id,
                    "is_active": requirement.is_active,
                },
            )


class ApplicationDocumentViewSet(viewsets.ModelViewSet):
    """Stored documents linked to applications.

    - List/retrieve are role-scoped: office staff see every document, an
      applicant only documents of applications they participate in.
    - ``create`` uploads a file and links it to the application atomically.
    - ``verify`` / ``reject`` move the verification state and stamp the reviewer.
    - ``download`` streams the private file to an authorized caller.
    """

    serializer_class = ApplicationDocumentSerializer
    permission_classes = [IsAuthenticated, ApplicationDocumentPermission]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["application__reference_number", "supporting_document__title"]
    ordering_fields = ["created_at", "verification_status"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = ApplicationDocument.objects.select_related(
            "application",
            "supporting_document",
            "document_requirement",
            "verified_by",
        )

        code = get_role_code(self.request.user)
        if code == RoleCode.APPLICANT:
            person_id = getattr(self.request.user, "person_id", None)
            if person_id is None:
                return queryset.none()
            queryset = queryset.filter(
                application__participants__person_id=person_id,
                application__participants__participant_role__in=APPLICANT_OWNER_ROLES,
            ).distinct()
        elif code not in STAFF_ROLE_CODES:
            return queryset.none()

        application = self.request.query_params.get("application")
        if application:
            queryset = queryset.filter(application_id=application)
        verification_status = self.request.query_params.get("verification_status")
        if verification_status:
            queryset = queryset.filter(verification_status=verification_status)
        requirement = self.request.query_params.get("document_requirement")
        if requirement:
            queryset = queryset.filter(document_requirement_id=requirement)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return ApplicationDocumentCreateSerializer
        if self.action in {"update", "partial_update"}:
            return ApplicationDocumentUpdateSerializer
        return ApplicationDocumentSerializer

    # --- upload --------------------------------------------------------------
    def _resolve_upload_application(self, user, application_id) -> Application:
        """Resolve the target application without disclosing its existence.

        An applicant may only reach their own applications, so a foreign id and
        a nonexistent id produce the same ``404``; staff roles (and the
        read-only surveyor, which is refused later by ``can_upload_to``) see the
        whole set.
        """
        queryset = Application.objects.all()
        if get_role_code(user) == RoleCode.APPLICANT:
            person_id = getattr(user, "person_id", None)
            if person_id is None:
                raise NotFound("No matching application.")
            queryset = queryset.filter(
                participants__person_id=person_id,
                participants__participant_role__in=APPLICANT_OWNER_ROLES,
            ).distinct()
        try:
            return queryset.get(pk=application_id)
        except Application.DoesNotExist:
            raise NotFound("No matching application.")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Ownership/role is decided here from the authenticated account; the
        # application id alone never grants upload rights.
        application = self._resolve_upload_application(
            request.user, data["application"]
        )
        if not can_upload_to(request.user, application):
            raise PermissionDenied(
                "You may not upload documents for this application."
            )
        if is_terminal(application):
            raise ValidationError(
                {
                    "application": (
                        "Documents cannot be changed on an application that is "
                        f"{application.status}."
                    )
                }
            )

        requirement = data.get("document_requirement")
        # A requirement tied to a specific type may only be used for an
        # application of that type (a NULL application_type is global).
        if (
            requirement is not None
            and requirement.application_type_id is not None
            and requirement.application_type_id != application.application_type_id
        ):
            raise ValidationError(
                {
                    "document_requirement": (
                        "This requirement does not apply to the "
                        "application's type."
                    )
                }
            )

        upload = data["file"]
        checksum = data["checksum"]
        original_filename = os.path.basename(getattr(upload, "name", "") or "")
        content_type = getattr(upload, "content_type", "") or ""
        title = (data.get("title") or "").strip() or original_filename

        # The physical file is written to private storage as part of
        # ``SupportingDocument`` creation. Track the stored name so it can be
        # removed if the surrounding transaction rolls back (e.g. the audit
        # write fails) — otherwise a failed upload would orphan the file.
        stored_file = None
        try:
            with transaction.atomic():
                # Lock the parent application row so uploads against the same
                # application are serialized. The duplicate check below and the
                # document association both run under this lock, which closes
                # the check-then-insert race that a bare ``exists()`` leaves.
                locked_application = Application.objects.select_for_update().get(
                    pk=application.pk
                )
                if is_terminal(locked_application):
                    raise ValidationError(
                        {
                            "application": (
                                "Documents cannot be changed on an application "
                                f"that is {locked_application.status}."
                            )
                        }
                    )
                if ApplicationDocument.objects.filter(
                    application=locked_application,
                    document_requirement=requirement,
                    supporting_document__checksum_sha256=checksum,
                ).exists():
                    raise ValidationError(
                        {
                            "file": (
                                "This file has already been provided for this "
                                "requirement."
                            )
                        }
                    )
                supporting = SupportingDocument.objects.create(
                    file=upload,
                    title=title,
                    original_filename=original_filename,
                    content_type=content_type,
                    size_bytes=upload.size,
                    # Checksum already computed during validation; the model
                    # keeps this value rather than recomputing it.
                    checksum_sha256=checksum,
                    uploaded_by=request.user,
                )
                stored_file = (supporting.file.storage, supporting.file.name)
                document = ApplicationDocument.objects.create(
                    application=locked_application,
                    supporting_document=supporting,
                    document_requirement=requirement,
                )
                log_activity(
                    request.user,
                    "document_uploaded",
                    "ApplicationDocument",
                    entity_id=document.pk,
                    application=locked_application,
                    details={
                        "supporting_document": supporting.pk,
                        "document_requirement": (
                            requirement.pk if requirement else None
                        ),
                    },
                )
        except Exception:
            # Any failure rolls the DB back; remove the just-written file so it
            # is not left orphaned. Only the file we created is touched.
            if stored_file is not None:
                storage, name = stored_file
                if name and storage.exists(name):
                    storage.delete(name)
            raise

        output = ApplicationDocumentSerializer(
            document, context=self.get_serializer_context()
        )
        return Response(output.data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        with transaction.atomic():
            document = serializer.save()
            log_activity(
                self.request.user,
                "document_updated",
                "ApplicationDocument",
                entity_id=document.pk,
                application=document.application,
            )

    def perform_destroy(self, instance):
        application = instance.application
        document_id = instance.pk
        supporting = instance.supporting_document
        supporting_id = supporting.pk
        # Capture the stored file identity before the rows are removed so the
        # deferred callback can delete exactly this file.
        file_storage = supporting.file.storage
        file_name = supporting.file.name
        with transaction.atomic():
            instance.delete()
            # The stored file belongs to this application only; remove the
            # ``SupportingDocument`` row once no other document references it.
            if not ApplicationDocument.objects.filter(
                supporting_document_id=supporting_id
            ).exists():
                supporting.delete()
                # Delete the physical file only after the transaction commits;
                # if anything below rolls back, the private file is preserved.
                transaction.on_commit(
                    lambda: file_storage.delete(file_name)
                    if file_name and file_storage.exists(file_name)
                    else None
                )
            log_activity(
                self.request.user,
                "document_deleted",
                "ApplicationDocument",
                entity_id=document_id,
                application=application,
                details={"supporting_document": supporting_id},
            )

    # --- review actions ------------------------------------------------------
    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        document = self.get_object()
        self._require_reviewable(document)
        payload = ApplicationDocumentVerifySerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        with transaction.atomic():
            document.verification_status = DocumentVerificationStatus.VERIFIED
            document.verified_by = request.user
            document.verified_at = timezone.now()
            if "original_seen" in payload.validated_data:
                document.original_seen = payload.validated_data["original_seen"]
            document.save(
                update_fields=[
                    "verification_status",
                    "verified_by",
                    "verified_at",
                    "original_seen",
                    "updated_at",
                ]
            )
            log_activity(
                request.user,
                "document_verified",
                "ApplicationDocument",
                entity_id=document.pk,
                application=document.application,
                details={"original_seen": document.original_seen},
            )
        return Response(
            ApplicationDocumentSerializer(
                document, context=self.get_serializer_context()
            ).data
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        document = self.get_object()
        self._require_reviewable(document)
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": ["A reason is required to reject a document."]})
        with transaction.atomic():
            document.verification_status = DocumentVerificationStatus.REJECTED
            document.verified_by = request.user
            document.verified_at = timezone.now()
            document.remarks = reason
            document.save(
                update_fields=[
                    "verification_status",
                    "verified_by",
                    "verified_at",
                    "remarks",
                    "updated_at",
                ]
            )
            log_activity(
                request.user,
                "document_rejected",
                "ApplicationDocument",
                entity_id=document.pk,
                application=document.application,
                details={"reason": reason},
            )
        return Response(
            ApplicationDocumentSerializer(
                document, context=self.get_serializer_context()
            ).data
        )

    def _require_reviewable(self, document):
        """Only a PENDING document on a non-terminal application is reviewable.

        Guarding the current state blocks re-verification and re-rejection, and
        ensures the original verifier/verification timestamp is never silently
        overwritten.
        """
        if is_terminal(document.application):
            raise ValidationError(
                {
                    "detail": (
                        "Documents cannot be reviewed on an application that is "
                        f"{document.application.status}."
                    )
                }
            )
        if document.verification_status != DocumentVerificationStatus.PENDING:
            raise ValidationError(
                {
                    "detail": (
                        "Only a pending document can be reviewed; this document "
                        f"is {document.verification_status}."
                    )
                }
            )

    # --- document views ------------------------------------------------------
    @action(detail=False, methods=["get"])
    def mine(self, request):
        """The authenticated user's own applicant documents (paginated)."""
        person_id = getattr(request.user, "person_id", None)
        queryset = self.filter_queryset(self.get_queryset())
        if person_id is None:
            queryset = queryset.none()
        else:
            queryset = queryset.filter(
                application__participants__person_id=person_id,
                application__participants__participant_role__in=APPLICANT_OWNER_ROLES,
            ).distinct()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        return Response(self.get_serializer(queryset, many=True).data)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        """Stream the private file to an authorized caller.

        ``get_object`` re-runs the object permission, so an applicant only ever
        reaches their own documents and the private file is never made public.
        """
        document = self.get_object()
        supporting = document.supporting_document
        file_field = supporting.file
        file_field.open("rb")
        filename = supporting.original_filename or os.path.basename(file_field.name)
        response = FileResponse(
            file_field,
            as_attachment=True,
            filename=filename,
            content_type=supporting.content_type or "application/octet-stream",
        )
        return response
