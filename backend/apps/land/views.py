"""Land / parcel read API (Stage 1).

Read-only viewsets over the existing ``LandParcel`` and ``Building`` models.
No write operation exists: the viewsets derive from ``ReadOnlyModelViewSet``
and restrict ``http_method_names`` to safe methods, so ``POST`` / ``PUT`` /
``PATCH`` / ``DELETE`` return ``405`` and no record is ever mutated.

Visibility is role-gated (see :mod:`apps.land.permissions`); the acting role
also decides which nested fields are serialized (internal notes/remarks and
ownership data). Geometry is never serialized and no GeoJSON is produced.
"""

from __future__ import annotations

from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated

from apps.land.models import Building, LandParcel
from apps.land.permissions import LandReadPermission
from apps.land.serializers import (
    BuildingDetailSerializer,
    BuildingListSerializer,
    ParcelDetailSerializer,
    ParcelListSerializer,
)


class _LandReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    """Shared read-only behaviour: role gate plus search/ordering conventions."""

    permission_classes = [IsAuthenticated, LandReadPermission]
    http_method_names = ["get", "head", "options"]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]


class ParcelViewSet(_LandReadOnlyViewSet):
    """``GET /api/parcels/`` (lean) and ``GET /api/parcels/{id}/`` (full)."""

    search_fields = ["local_reference", "official_land_id"]
    ordering_fields = [
        "created_at",
        "local_reference",
        "official_land_id",
        "status",
        "recorded_area_sqm",
    ]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = LandParcel.objects.prefetch_related(
            "buildings__land_parcel",
            "ownerships__person",
            "outgoing_relationships__application",
            "incoming_relationships__application",
            "boundary_references__neighboring_parcel",
            "application_parcels__application",
        )
        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ParcelDetailSerializer
        return ParcelListSerializer


class BuildingViewSet(_LandReadOnlyViewSet):
    """``GET /api/buildings/`` and ``GET /api/buildings/{id}/``."""

    search_fields = ["name", "local_reference"]
    ordering_fields = ["created_at", "name", "number_of_floors"]
    ordering = ["land_parcel", "name"]

    def get_queryset(self):
        queryset = Building.objects.select_related("land_parcel")
        land_parcel = self.request.query_params.get("land_parcel")
        if land_parcel:
            queryset = queryset.filter(land_parcel_id=land_parcel)
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return BuildingDetailSerializer
        return BuildingListSerializer
