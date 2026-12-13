"""Reference-data API for application types."""

from rest_framework import filters, viewsets
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated

from apps.accounts.permissions import IsAdministrator
from apps.applications.models import ApplicationType
from apps.applications.serializers import ApplicationTypeSerializer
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
        application_type = serializer.save()
        log_activity(
            self.request.user,
            "application_type_created",
            "ApplicationType",
            entity_id=application_type.pk,
        )

    def perform_update(self, serializer):
        application_type = serializer.save()
        log_activity(
            self.request.user,
            "application_type_updated",
            "ApplicationType",
            entity_id=application_type.pk,
        )
