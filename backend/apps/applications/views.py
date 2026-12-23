"""Application management API: lifecycle, participants and representatives.

Reference data (application types) keeps its existing endpoint. Application
lifecycle changes flow exclusively through :mod:`apps.applications.workflow`.
"""

from django.db import transaction
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.mixins import DestroyModelMixin, RetrieveModelMixin, UpdateModelMixin
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsAdministrator, get_role_code
from apps.accounts.roles import RoleCode
from apps.applications import workflow
from apps.applications.models import (
    Application,
    ApplicationChannel,
    ApplicationParticipant,
    ApplicationStatus,
    ApplicationType,
    AuthorizedRepresentative,
    ParticipantRole,
)
from apps.applications.permissions import (
    APPLICANT_OWNER_ROLES,
    RELATIONSHIP_WRITE_ROLES,
    STAFF_ROLE_CODES,
    ApplicationChildPermission,
    ApplicationPermission,
    is_terminal,
    participant_removal_block_reason,
    participant_role_change_block_reason,
)
from apps.applications.serializers import (
    ActivityLogSerializer,
    ApplicationCreateSerializer,
    ApplicationParticipantSerializer,
    ApplicationSerializer,
    ApplicationTypeSerializer,
    ApplicationUpdateSerializer,
    AuthorizedRepresentativeSerializer,
)
from apps.audit.models import ActivityLog
from apps.audit.services import log_activity


class ApplicationTypeViewSet(viewsets.ModelViewSet):
    """Configurable application-type catalogue.

    Readable by any authenticated user; created/updated by administrators only.
    """

    queryset = ApplicationType.objects.all()
    serializer_class = ApplicationTypeSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["code", "name"]
    ordering_fields = ["name", "code", "created_at"]
    ordering = ["name"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [IsAuthenticated()]
        return [IsAdministrator()]

    def perform_create(self, serializer):
        with transaction.atomic():
            application_type = serializer.save()
            log_activity(
                self.request.user,
                "application_type_created",
                "ApplicationType",
                entity_id=application_type.pk,
            )

    def perform_update(self, serializer):
        with transaction.atomic():
            application_type = serializer.save()
            log_activity(
                self.request.user,
                "application_type_updated",
                "ApplicationType",
                entity_id=application_type.pk,
            )


class ApplicationViewSet(viewsets.ModelViewSet):
    """Application lifecycle API.

    - List/retrieve are scoped by role: office staff see the whole queue,
      applicants only applications they participate in.
    - Status only ever changes through the ``workflow`` service, via the
      lifecycle actions (``submit``, ``withdraw``, ``review``, ``decision``,
      ``transition``).
    """

    serializer_class = ApplicationSerializer
    permission_classes = [IsAuthenticated, ApplicationPermission]
    http_method_names = ["get", "post", "patch", "head", "options"]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["reference_number"]
    ordering_fields = ["created_at", "submitted_at", "status"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = Application.objects.select_related(
            "application_type", "created_by"
        ).prefetch_related("participants__person", "representatives__person")

        code = get_role_code(self.request.user)
        if code == RoleCode.APPLICANT:
            person_id = getattr(self.request.user, "person_id", None)
            if person_id is None:
                return queryset.none()
            queryset = queryset.filter(
                participants__person_id=person_id,
                participants__participant_role__in=APPLICANT_OWNER_ROLES,
            ).distinct()
        elif code not in STAFF_ROLE_CODES:
            return queryset.none()

        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)
        application_type = self.request.query_params.get("application_type")
        if application_type:
            queryset = queryset.filter(application_type_id=application_type)
        channel = self.request.query_params.get("channel")
        if channel:
            queryset = queryset.filter(channel=channel)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return ApplicationCreateSerializer
        if self.action in {"update", "partial_update"}:
            return ApplicationUpdateSerializer
        return ApplicationSerializer

    # --- create --------------------------------------------------------------
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = self._create_application(request, serializer.validated_data)
        output = ApplicationSerializer(
            application, context=self.get_serializer_context()
        )
        return Response(output.data, status=status.HTTP_201_CREATED)

    def _create_application(self, request, validated_data):
        user = request.user
        notes = validated_data.get("notes", "")

        with transaction.atomic():
            if get_role_code(user) == RoleCode.APPLICANT:
                person = getattr(user, "person", None)
                if person is None:
                    raise ValidationError(
                        {"detail": "Your account is not linked to a personal record."}
                    )
                application = Application.objects.create(
                    application_type=validated_data["application_type"],
                    channel=ApplicationChannel.ONLINE,
                    status=ApplicationStatus.DRAFT,
                    created_by=None,
                    notes=notes,
                )
                ApplicationParticipant.objects.create(
                    application=application,
                    person=person,
                    participant_role=ParticipantRole.APPLICANT,
                    is_primary=True,
                )
            else:
                application = Application.objects.create(
                    application_type=validated_data["application_type"],
                    channel=validated_data.get("channel", ApplicationChannel.WALK_IN),
                    status=ApplicationStatus.DRAFT,
                    created_by=user,
                    notes=notes,
                )

            log_activity(
                user,
                "application_created",
                "Application",
                entity_id=application.pk,
                application=application,
                details={
                    "channel": application.channel,
                    "application_type": application.application_type_id,
                },
            )
        return application

    def perform_update(self, serializer):
        with transaction.atomic():
            application = serializer.save()
            log_activity(
                self.request.user,
                "application_updated",
                "Application",
                entity_id=application.pk,
                application=application,
            )

    # --- lifecycle actions ---------------------------------------------------
    def _run_transition(self, request, application, to_status, *, reason=""):
        try:
            workflow.transition(application, to_status, request.user, reason=reason)
        except workflow.InvalidTransitionError as exc:
            raise ValidationError({"status": [str(exc)]}) from exc
        except workflow.TransitionForbiddenError as exc:
            raise PermissionDenied(str(exc)) from exc
        application.refresh_from_db()
        return Response(
            ApplicationSerializer(
                application, context=self.get_serializer_context()
            ).data
        )

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        application = self.get_object()
        return self._run_transition(request, application, ApplicationStatus.SUBMITTED)

    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        application = self.get_object()
        return self._run_transition(request, application, ApplicationStatus.WITHDRAWN)

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        application = self.get_object()
        return self._run_transition(request, application, ApplicationStatus.UNDER_REVIEW)

    @action(detail=True, methods=["post"])
    def decision(self, request, pk=None):
        application = self.get_object()
        decision = request.data.get("decision")
        reason = str(request.data.get("reason") or "")
        allowed = {
            ApplicationStatus.ACCEPTED,
            ApplicationStatus.REJECTED,
            ApplicationStatus.RETURNED_FOR_CORRECTION,
        }
        if decision not in allowed:
            raise ValidationError(
                {"decision": ["Must be one of ACCEPTED, REJECTED or RETURNED_FOR_CORRECTION."]}
            )
        return self._run_transition(request, application, decision, reason=reason)

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        application = self.get_object()
        to_status = request.data.get("to_status")
        reason = str(request.data.get("reason") or "")
        if to_status not in ApplicationStatus.values:
            raise ValidationError({"to_status": ["Unknown application status."]})
        return self._run_transition(request, application, to_status, reason=reason)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        application = self.get_object()
        logs = (
            ActivityLog.objects.filter(application=application)
            .select_related("actor")
            .order_by("occurred_at", "id")
        )
        return Response(ActivityLogSerializer(logs, many=True).data)

    # --- participants / representatives --------------------------------------
    @action(detail=True, methods=["get", "post"], url_path="participants")
    def participants(self, request, pk=None):
        application = self.get_object()
        if request.method == "GET":
            queryset = application.participants.select_related("person")
            return Response(ApplicationParticipantSerializer(queryset, many=True).data)
        self._require_relationship_writer(application)
        serializer = ApplicationParticipantSerializer(
            data=request.data, context={"application": application, "request": request}
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            participant = serializer.save(application=application)
            log_activity(
                request.user,
                "application_participant_added",
                "ApplicationParticipant",
                entity_id=participant.pk,
                application=application,
                details={
                    "person": participant.person_id,
                    "role": participant.participant_role,
                },
            )
        return Response(
            ApplicationParticipantSerializer(participant).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get", "post"], url_path="representatives")
    def representatives(self, request, pk=None):
        application = self.get_object()
        if request.method == "GET":
            queryset = application.representatives.select_related("person")
            return Response(AuthorizedRepresentativeSerializer(queryset, many=True).data)
        self._require_relationship_writer(application)
        serializer = AuthorizedRepresentativeSerializer(
            data=request.data, context={"application": application, "request": request}
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            representative = serializer.save(application=application)
            log_activity(
                request.user,
                "application_representative_added",
                "AuthorizedRepresentative",
                entity_id=representative.pk,
                application=application,
                details={"person": representative.person_id},
            )
        return Response(
            AuthorizedRepresentativeSerializer(representative).data,
            status=status.HTTP_201_CREATED,
        )

    def _require_relationship_writer(self, application):
        if get_role_code(self.request.user) not in RELATIONSHIP_WRITE_ROLES:
            raise PermissionDenied(
                "Your role may not manage application participants or representatives."
            )
        if is_terminal(application):
            raise ValidationError(
                {
                    "detail": (
                        "Participants and representatives cannot be changed on an "
                        f"application that is {application.status}."
                    )
                }
            )


class _ApplicationChildViewSet(
    RetrieveModelMixin, UpdateModelMixin, DestroyModelMixin, viewsets.GenericViewSet
):
    """Base for participant/representative detail management."""

    permission_classes = [IsAuthenticated, ApplicationChildPermission]
    http_method_names = ["get", "patch", "delete", "head", "options"]
    entity_type = ""
    update_action = ""
    delete_action = ""

    def get_queryset(self):
        queryset = super().get_queryset()
        code = get_role_code(self.request.user)
        if code == RoleCode.APPLICANT:
            person_id = getattr(self.request.user, "person_id", None)
            if person_id is None:
                return queryset.none()
            return queryset.filter(
                application__participants__person_id=person_id,
                application__participants__participant_role__in=APPLICANT_OWNER_ROLES,
            ).distinct()
        if code in STAFF_ROLE_CODES:
            return queryset
        return queryset.none()

    def perform_update(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            log_activity(
                self.request.user,
                self.update_action,
                self.entity_type,
                entity_id=instance.pk,
                application=instance.application,
            )

    def perform_destroy(self, instance):
        application = instance.application
        entity_id = instance.pk
        with transaction.atomic():
            instance.delete()
            log_activity(
                self.request.user,
                self.delete_action,
                self.entity_type,
                entity_id=entity_id,
                application=application,
            )


class ApplicationParticipantViewSet(_ApplicationChildViewSet):
    """Update/remove an application participant."""

    queryset = ApplicationParticipant.objects.select_related("person", "application")
    serializer_class = ApplicationParticipantSerializer
    entity_type = "ApplicationParticipant"
    update_action = "application_participant_updated"
    delete_action = "application_participant_removed"

    def perform_update(self, serializer):
        instance = serializer.instance
        new_role = serializer.validated_data.get(
            "participant_role", instance.participant_role
        )
        reason = participant_role_change_block_reason(instance, new_role)
        if reason:
            raise ValidationError({"participant_role": [reason]})
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        reason = participant_removal_block_reason(instance)
        if reason:
            raise ValidationError({"detail": [reason]})
        super().perform_destroy(instance)


class AuthorizedRepresentativeViewSet(_ApplicationChildViewSet):
    """Update/remove an authorized representative."""

    queryset = AuthorizedRepresentative.objects.select_related("person", "application")
    serializer_class = AuthorizedRepresentativeSerializer
    entity_type = "AuthorizedRepresentative"
    update_action = "application_representative_updated"
    delete_action = "application_representative_removed"
