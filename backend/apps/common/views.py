"""Shared reference-data API and lightweight operational endpoints.

The health/readiness probes are plain Django views (no DRF permissions), so they
stay reachable without authentication. Reference-data endpoints are DRF views
with explicit permissions.
"""

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from rest_framework import filters, viewsets
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated

from apps.accounts.permissions import IsAdministrator
from apps.audit.services import log_activity
from apps.common.models import Category
from apps.common.serializers import CategorySerializer


@require_GET
def health(request):
    """Liveness probe: the process is up and serving requests."""
    return JsonResponse({"status": "ok"})


@require_GET
def readiness(request):
    """Readiness probe: dependencies (database) are reachable."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # pragma: no cover - depends on live infrastructure
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ready"})


class CategoryViewSet(viewsets.ModelViewSet):
    """Configurable lookup categories.

    Readable by any authenticated user; created/updated by administrators only.
    Deactivation (``is_active=false``) is preferred over deletion.
    """

    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["code", "name"]
    ordering_fields = ["category_type", "name", "created_at"]
    ordering = ["category_type", "name"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [IsAuthenticated()]
        return [IsAdministrator()]

    def get_queryset(self):
        queryset = super().get_queryset()
        category_type = self.request.query_params.get("category_type")
        if category_type:
            queryset = queryset.filter(category_type=category_type)
        return queryset

    def perform_create(self, serializer):
        category = serializer.save()
        log_activity(self.request.user, "category_created", "Category", entity_id=category.pk)

    def perform_update(self, serializer):
        category = serializer.save()
        log_activity(self.request.user, "category_updated", "Category", entity_id=category.pk)
