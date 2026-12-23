"""Survey management API: read, manage and drive survey-task lifecycle.

Applicants see a restricted status view of surveys for their own applications;
surveyors see only their assigned tasks; registration officers are read-only
across the whole set; managers and administrators create, assign, schedule and
reassign tasks.

Every lifecycle *mutation* is delegated to :mod:`apps.surveying.workflow` — the
views never touch ``status`` or the audit fields directly. Each action locks the
task row, rechecks permissions and state, calls the workflow service, and keeps
the survey change, the (coupled) application transition and the audit record in
one transaction so a failure leaves nothing behind.
"""

from __future__ import annotations

import os

from django.db import transaction
from django.http import FileResponse
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import (
    MethodNotAllowed,
    PermissionDenied,
    ValidationError,
)
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import get_role_code
from apps.accounts.roles import RoleCode
from apps.applications import workflow as application_workflow
from apps.applications.models import Application
from apps.applications.permissions import APPLICANT_OWNER_ROLES, is_terminal
from apps.applications.serializers import ActivityLogSerializer
from apps.audit.models import ActivityLog
from apps.audit.services import log_activity
from apps.surveying import workflow as survey_workflow
from apps.surveying.models import (
    GISFile,
    GISFileType,
    SurveyTask,
    SurveyTaskStatus,
)
from apps.surveying.permissions import SURVEY_READ_ALL_ROLES, SurveyTaskPermission
from apps.surveying.serializers import (
    MAX_GIS_FILE_SIZE_BYTES,
    ApplicantSurveyTaskSerializer,
    GISFileSerializer,
    GISFileUploadSerializer,
    SurveyTaskCreateSerializer,
    SurveyTaskSerializer,
    SurveyTaskUpdateSerializer,
)

# A task is "active" (blocking a second one for the same application) until it
# reaches a terminal state.
_TERMINAL_SURVEY_STATUSES = frozenset(
    {SurveyTaskStatus.APPROVED, SurveyTaskStatus.CANCELLED}
)

# The audit entity label shared by every survey-task ActivityLog row.
_SURVEY_ENTITY_TYPE = "SurveyTask"

# Early, best-effort request-body guard for GIS uploads. The multipart envelope
# adds a small amount of overhead around the single file part, so the guard
# allows a margin above the per-file cap and never replaces the authoritative
# per-file size check in the serializer.
_GIS_MULTIPART_OVERHEAD_BYTES = 1 * 1024 * 1024
_MAX_GIS_REQUEST_BODY_BYTES = MAX_GIS_FILE_SIZE_BYTES + _GIS_MULTIPART_OVERHEAD_BYTES


class SurveyTaskViewSet(viewsets.ModelViewSet):
    """Survey tasks: role-scoped reads, office-managed create/update/lifecycle."""

    permission_classes = [IsAuthenticated, SurveyTaskPermission]
    # ``delete`` is only defined for the nested GIS-file route; the survey-task
    # detail route must never be hard-deleted (see ``destroy`` below).
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["application__reference_number"]
    ordering_fields = ["created_at", "scheduled_date", "status"]
    ordering = ["-created_at"]

    def destroy(self, request, *args, **kwargs):
        """Never hard-delete a survey task; DELETE is defined only for GIS files.

        A task is closed through the lifecycle (cancel), not removed, so the
        inherited ``ModelViewSet.destroy`` is disabled to keep the task row and
        its audit trail intact.
        """
        raise MethodNotAllowed("DELETE")

    # --- queryset & serialization ---------------------------------------------

    def get_queryset(self):
        queryset = SurveyTask.objects.select_related(
            "application",
            "application__application_type",
            "assigned_surveyor",
            "reviewed_by",
        )

        user = self.request.user
        code = get_role_code(user)
        if code in SURVEY_READ_ALL_ROLES:
            pass
        elif code == RoleCode.CADASTRAL_SURVEYOR:
            queryset = queryset.filter(assigned_surveyor=user)
        elif code == RoleCode.APPLICANT:
            queryset = self._restrict_to_owned(queryset, user)
        else:
            return queryset.none()

        application = self.request.query_params.get("application")
        if application:
            queryset = queryset.filter(application_id=application)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        assigned_surveyor = self.request.query_params.get("assigned_surveyor")
        if assigned_surveyor:
            queryset = queryset.filter(assigned_surveyor_id=assigned_surveyor)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return SurveyTaskCreateSerializer
        if self.action in {"update", "partial_update"}:
            return SurveyTaskUpdateSerializer
        if get_role_code(self.request.user) == RoleCode.APPLICANT:
            return ApplicantSurveyTaskSerializer
        return SurveyTaskSerializer

    @staticmethod
    def _restrict_to_owned(queryset, user):
        """Limit ``queryset`` to applications ``user`` owns as an applicant."""
        person_id = getattr(user, "person_id", None)
        if person_id is None:
            return queryset.none()
        return queryset.filter(
            application__participants__person_id=person_id,
            application__participants__participant_role__in=APPLICANT_OWNER_ROLES,
        ).distinct()

    # --- create / update ------------------------------------------------------

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        application = data["application"]

        with transaction.atomic():
            # Lock the application row so two concurrent creates for the same
            # application are serialized: the "one active task" check below can
            # never be raced into a duplicate.
            locked = Application.objects.select_for_update().get(pk=application.pk)
            self._ensure_creatable(locked)
            if (
                SurveyTask.objects.filter(application=locked)
                .exclude(status__in=_TERMINAL_SURVEY_STATUSES)
                .exists()
            ):
                raise ValidationError(
                    {
                        "application": [
                            "This application already has an active survey task."
                        ]
                    }
                )
            task = SurveyTask.objects.create(
                application=locked,
                assigned_surveyor=data.get("assigned_surveyor"),
                scheduled_date=data.get("scheduled_date"),
                instructions=data.get("instructions", ""),
                status=SurveyTaskStatus.ASSIGNED,
            )
            log_activity(
                request.user,
                "survey_task_created",
                _SURVEY_ENTITY_TYPE,
                entity_id=task.pk,
                application=locked,
                details={
                    "assigned_surveyor": task.assigned_surveyor_id,
                    "scheduled_date": (
                        task.scheduled_date.isoformat()
                        if task.scheduled_date
                        else None
                    ),
                },
            )

        output = SurveyTaskSerializer(task, context=self.get_serializer_context())
        return Response(output.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        with transaction.atomic():
            # Lock the row so a concurrent PATCH (or lifecycle action) on the
            # same task cannot interleave; the state/application checks below run
            # against the locked row.
            instance = get_object_or_404(
                SurveyTask.objects.select_for_update().select_related("application"),
                pk=kwargs.get("pk"),
            )
            self.check_object_permissions(request, instance)
            self._ensure_editable(instance)

            serializer = self.get_serializer(
                instance, data=request.data, partial=partial
            )
            serializer.is_valid(raise_exception=True)
            task = serializer.save()

            log_activity(
                request.user,
                "survey_task_updated",
                _SURVEY_ENTITY_TYPE,
                entity_id=task.pk,
                application=task.application,
                details={
                    "assigned_surveyor": task.assigned_surveyor_id,
                    "scheduled_date": (
                        task.scheduled_date.isoformat()
                        if task.scheduled_date
                        else None
                    ),
                },
            )

        output = SurveyTaskSerializer(task, context=self.get_serializer_context())
        return Response(output.data)

    # --- lifecycle actions ----------------------------------------------------

    def _run_survey_transition(self, request, to_status, *, reason=""):
        """Lock, recheck, and apply a lifecycle move via the workflow service."""
        with transaction.atomic():
            # Lock only the base task row. ``assigned_surveyor``/``reviewed_by``
            # are nullable, so joining them here would put them on the nullable
            # side of an outer join and Postgres rejects ``FOR UPDATE`` there;
            # the workflow re-reads what it needs from the locked row.
            task = get_object_or_404(
                SurveyTask.objects.select_for_update().select_related(
                    "application",
                    "application__application_type",
                ),
                pk=self.kwargs["pk"],
            )
            # Recheck visibility/permission against the locked row before acting.
            self.check_object_permissions(request, task)
            try:
                task = survey_workflow.transition(
                    task, to_status, request.user, reason=reason
                )
            except survey_workflow.InvalidSurveyTransitionError as exc:
                raise ValidationError({"status": [str(exc)]}) from exc
            except survey_workflow.SurveyTransitionForbiddenError as exc:
                raise PermissionDenied(str(exc)) from exc
            except application_workflow.TransitionError as exc:
                # The coupled application move was rejected; surface the reason
                # rather than hiding it, and let the transaction roll back.
                raise ValidationError({"application": [str(exc)]}) from exc

        return Response(
            SurveyTaskSerializer(task, context=self.get_serializer_context()).data
        )

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        return self._run_survey_transition(request, SurveyTaskStatus.IN_PROGRESS)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        return self._run_survey_transition(request, SurveyTaskStatus.SUBMITTED)

    @action(detail=True, methods=["post"], url_path="return", url_name="return")
    def return_for_correction(self, request, pk=None):
        reason = str(request.data.get("reason") or "")
        return self._run_survey_transition(
            request, SurveyTaskStatus.RETURNED_FOR_CORRECTION, reason=reason
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        # Approval remarks are optional; an empty value leaves the field empty.
        reason = str(request.data.get("reason") or "")
        return self._run_survey_transition(
            request, SurveyTaskStatus.APPROVED, reason=reason
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        reason = str(request.data.get("reason") or "")
        return self._run_survey_transition(
            request, SurveyTaskStatus.CANCELLED, reason=reason
        )

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        task = get_object_or_404(
            SurveyTask.objects.select_related("application"), pk=pk
        )
        self.check_object_permissions(request, task)
        logs = (
            ActivityLog.objects.filter(
                entity_type=_SURVEY_ENTITY_TYPE, entity_id=str(task.pk)
            )
            .select_related("actor")
            .order_by("occurred_at", "id")
        )
        return Response(ActivityLogSerializer(logs, many=True).data)

    # --- personal listing -----------------------------------------------------

    @action(detail=False, methods=["get"])
    def mine(self, request):
        """The caller's own personal survey tasks.

        Applicant: tasks for applications they own (restricted shape).
        Surveyor: tasks assigned to them (internal shape). Office roles are
        rejected by the permission layer (403).
        """
        code = get_role_code(request.user)
        queryset = SurveyTask.objects.select_related(
            "application", "application__application_type", "assigned_surveyor"
        )
        if code == RoleCode.CADASTRAL_SURVEYOR:
            queryset = queryset.filter(assigned_surveyor=request.user)
            serializer_class = SurveyTaskSerializer
        else:
            queryset = self._restrict_to_owned(queryset, request.user)
            serializer_class = ApplicantSurveyTaskSerializer

        queryset = self.filter_queryset(queryset)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = serializer_class(page, many=True)
            return self.get_paginated_response(serializer.data)
        return Response(serializer_class(queryset, many=True).data)

    # --- GIS deliverables -----------------------------------------------------

    def _locked_task(self, pk):
        """Fetch the base task row under a row lock.

        ``assigned_surveyor``/``reviewed_by`` are nullable, so joining them
        would place them on the nullable side of an outer join and Postgres
        rejects ``FOR UPDATE`` there; only the non-null ``application`` (and its
        type) are joined.
        """
        return get_object_or_404(
            SurveyTask.objects.select_for_update().select_related(
                "application", "application__application_type"
            ),
            pk=pk,
        )

    @action(detail=True, methods=["get", "post"], url_path="files", url_name="files")
    def files(self, request, pk=None):
        """List (GET) or upload (POST) the GIS files of a survey task.

        Object permission is rechecked here against the task: the read roles
        (office + owning surveyor) may list, the upload roles (office + assigned
        surveyor) may upload. Applicants are refused at the class level.
        """
        task = get_object_or_404(
            SurveyTask.objects.select_related(
                "application", "application__application_type"
            ),
            pk=pk,
        )
        self.check_object_permissions(request, task)
        if request.method == "POST":
            oversized = self._reject_oversized_request_body(request)
            if oversized is not None:
                return oversized
            return self._upload_gis_file(request, task)
        return self._list_gis_files(request, task)

    @staticmethod
    def _reject_oversized_request_body(request):
        """Reject a declared body over the cap before the multipart parser runs.

        Reads only ``Content-Length`` (never the body), so an oversized upload is
        refused without streaming it. The header is client-supplied, so this is a
        best-effort early guard and does not replace the authoritative per-file
        size check in the serializer; deployments should still cap the request
        body at the reverse proxy.
        """
        try:
            length = int(request.META.get("CONTENT_LENGTH"))
        except (TypeError, ValueError):
            return None
        if length <= _MAX_GIS_REQUEST_BODY_BYTES:
            return None
        return Response(
            {
                "file": [
                    "Request body exceeds the maximum allowed size of "
                    f"{_MAX_GIS_REQUEST_BODY_BYTES // (1024 * 1024)} MiB."
                ]
            },
            status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        )

    def _list_gis_files(self, request, task):
        queryset = task.gis_files.select_related("uploaded_by", "land_parcel").all()
        context = self.get_serializer_context()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = GISFileSerializer(page, many=True, context=context)
            return self.get_paginated_response(serializer.data)
        return Response(GISFileSerializer(queryset, many=True, context=context).data)

    def _upload_gis_file(self, request, task):
        serializer = GISFileUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        upload = data["file"]
        checksum = data["checksum"]
        land_parcel = data.get("land_parcel")
        original_filename = os.path.basename(getattr(upload, "name", "") or "")

        # The physical file is written as part of ``GISFile`` creation; track the
        # stored name so a rollback (e.g. a failed audit write) removes it rather
        # than leaving an orphan.
        stored_file = None
        try:
            with transaction.atomic():
                # Lock the task row so concurrent uploads of the same content are
                # serialized: the duplicate check and the insert share the lock,
                # closing the check-then-insert race.
                locked = self._locked_task(task.pk)
                self.check_object_permissions(request, locked)

                application = locked.application
                if is_terminal(application):
                    raise ValidationError(
                        {
                            "detail": (
                                "GIS files cannot be added to an application "
                                f"that is {application.status}."
                            )
                        }
                    )
                if locked.status == SurveyTaskStatus.APPROVED:
                    raise ValidationError(
                        {
                            "detail": (
                                "GIS files cannot be added after the survey has "
                                "been approved."
                            )
                        }
                    )
                if land_parcel is not None and not (
                    application.application_parcels.filter(
                        land_parcel=land_parcel
                    ).exists()
                ):
                    raise ValidationError(
                        {
                            "land_parcel": (
                                "The selected parcel is not part of this "
                                "application."
                            )
                        }
                    )
                if GISFile.objects.filter(
                    survey_task=locked, checksum_sha256=checksum
                ).exists():
                    raise ValidationError(
                        {
                            "file": (
                                "This file has already been uploaded for this "
                                "survey task."
                            )
                        }
                    )
                gis_file = GISFile(
                    survey_task=locked,
                    land_parcel=land_parcel,
                    file_type=data.get("file_type", GISFileType.OTHER),
                    original_filename=original_filename,
                    checksum_sha256=checksum,
                    uploaded_by=request.user,
                    notes=data.get("notes", ""),
                )
                # Django commits the physical file during ``pre_save`` (before
                # the row INSERT), so write the file and capture its stored name
                # *first*. If the INSERT then fails, the cleanup below still knows
                # the exact stored name and can remove the orphan.
                gis_file.file.save(upload.name, upload, save=False)
                stored_file = (gis_file.file.storage, gis_file.file.name)
                gis_file.save()
                log_activity(
                    request.user,
                    "survey_gis_file_uploaded",
                    _SURVEY_ENTITY_TYPE,
                    entity_id=locked.pk,
                    application=application,
                    details={
                        "gis_file": gis_file.pk,
                        "original_filename": original_filename,
                        "checksum_sha256": checksum,
                        "file_type": gis_file.file_type,
                        "land_parcel": land_parcel.pk if land_parcel else None,
                    },
                )
        except Exception:
            # The DB is rolled back; remove the just-written file so it is not
            # left orphaned. Only the file this request created is touched.
            if stored_file is not None:
                storage, name = stored_file
                if name and storage.exists(name):
                    storage.delete(name)
            raise

        output = GISFileSerializer(gis_file, context=self.get_serializer_context())
        return Response(output.data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["get"],
        url_path=r"files/(?P<file_id>[^/.]+)/download",
        url_name="file-download",
    )
    def file_download(self, request, pk=None, file_id=None):
        """Stream a private GIS file to an authorized caller.

        Authorization is rechecked on every request: object permission is
        evaluated against the task (so a surveyor only reaches their own task),
        and the file is looked up *within* that task, so a guessed file id from
        another task returns 404. The stored URL is never exposed.
        """
        task = get_object_or_404(
            SurveyTask.objects.select_related("application"), pk=pk
        )
        self.check_object_permissions(request, task)
        gis_file = get_object_or_404(task.gis_files.all(), pk=file_id)
        file_field = gis_file.file
        file_field.open("rb")
        filename = gis_file.original_filename or os.path.basename(file_field.name)
        return FileResponse(
            file_field,
            as_attachment=True,
            filename=filename,
            content_type="application/octet-stream",
        )

    @action(
        detail=True,
        methods=["delete"],
        url_path=r"files/(?P<file_id>[^/.]+)",
        url_name="file-detail",
    )
    def file_delete(self, request, pk=None, file_id=None):
        """Delete a GIS file record and, after commit, its private file.

        Deletion is refused for an approved survey (no existing business rule
        permits removing a deliverable once it has been signed off) and for a
        terminal application. The task row is locked first (the same order as
        upload and approval) and its state is re-read under the lock, so a task
        that is approved concurrently cannot have its file removed. The DB
        deletion, the deferred physical-file removal and the audit record are
        kept in one transaction.
        """
        task = get_object_or_404(
            SurveyTask.objects.select_related("application"), pk=pk
        )
        self.check_object_permissions(request, task)

        with transaction.atomic():
            # Re-read and lock the task, then recheck its state under the lock.
            locked = self._locked_task(pk)
            self.check_object_permissions(request, locked)
            gis_file = get_object_or_404(
                GISFile.objects.select_for_update(), pk=file_id, survey_task=locked
            )
            if locked.status == SurveyTaskStatus.APPROVED:
                raise ValidationError(
                    {
                        "detail": (
                            "GIS files cannot be deleted from an approved survey."
                        )
                    }
                )
            if is_terminal(locked.application):
                raise ValidationError(
                    {
                        "detail": (
                            "GIS files cannot be changed on an application that "
                            f"is {locked.application.status}."
                        )
                    }
                )
            file_storage = gis_file.file.storage
            file_name = gis_file.file.name
            gis_file_id = gis_file.pk
            original_filename = gis_file.original_filename
            checksum = gis_file.checksum_sha256

            # Only remove the physical file when no other GISFile row still
            # references the same stored name (defensive against a shared store).
            shared = (
                GISFile.objects.filter(file=file_name)
                .exclude(pk=gis_file_id)
                .exists()
            )
            gis_file.delete()
            if not shared:
                # Remove the private file only after the transaction commits; if
                # anything below rolls back, the file is preserved.
                transaction.on_commit(
                    lambda: file_storage.delete(file_name)
                    if file_name and file_storage.exists(file_name)
                    else None
                )
            log_activity(
                request.user,
                "survey_gis_file_deleted",
                _SURVEY_ENTITY_TYPE,
                entity_id=locked.pk,
                application=locked.application,
                details={
                    "gis_file": gis_file_id,
                    "original_filename": original_filename,
                    "checksum_sha256": checksum,
                },
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    # --- guards ---------------------------------------------------------------

    def _ensure_creatable(self, application):
        """Reject a new task for a non-survey or closed application."""
        try:
            survey_workflow.ensure_survey_requestable(application)
        except survey_workflow.InvalidSurveyTransitionError as exc:
            raise ValidationError({"application": [str(exc)]}) from exc

    def _ensure_editable(self, task):
        """Allow edits only before submission, on a non-terminal application.

        ``reassignment_allowed`` is the workflow's pre-submission gate (true
        while the task is ASSIGNED or IN_PROGRESS); schedule and instruction
        edits share that window.
        """
        if is_terminal(task.application):
            raise ValidationError(
                {
                    "detail": (
                        "A survey task cannot be changed on an application that "
                        f"is {task.application.status}."
                    )
                }
            )
        if not survey_workflow.reassignment_allowed(task):
            raise ValidationError(
                {
                    "status": (
                        "A survey task can only be scheduled, edited or "
                        f"reassigned before submission; this task is {task.status}."
                    )
                }
            )
