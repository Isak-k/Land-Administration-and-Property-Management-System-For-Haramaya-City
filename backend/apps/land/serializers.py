"""Serializers for the land / parcel read API (Stage 1).

Every field here is read-only: Stage 1 exposes no write operation, so no
serializer has writable input. Two parcel representations exist (a lean list
and a full detail) and the detail carries nested read-only sub-resources.

The acting role is read from the serializer context (the request) and decides
which fields are *omitted* from the output:

- internal ``notes`` / ``remarks`` / ``reference_description`` fields are
  returned only to ``MANAGER``, ``ADMINISTRATOR`` and ``REGISTRATION_OFFICER``;
- the whole ``ownerships`` key is omitted for ``CADASTRAL_SURVEYOR`` (and for
  any role that is not an ownership role).

Geometry is never represented: neither ``LandParcel.geometry`` nor
``Building.footprint_geometry`` appears in any field list below.
"""

from __future__ import annotations

from rest_framework import serializers

from apps.accounts.models import Person
from apps.land.models import (
    ApplicationParcel,
    Building,
    LandParcel,
    ParcelBoundaryReference,
    ParcelOwnership,
    ParcelRelationship,
)
from apps.land.permissions import can_view_internal_notes, can_view_ownership


def _acting_user(context) -> object:
    """The request's user carried by the serializer context, or ``None``."""
    request = (context or {}).get("request")
    return getattr(request, "user", None)


class _RoleAwareSerializerMixin:
    """Drop role-restricted fields from the serialized output.

    ``internal_fields`` names the fields removed when the acting role may not
    see internal notes/remarks; ``ownership_field`` names the single key removed
    when the role may not see ownership data. When no request is present in the
    context the acting user is ``None``, so the restricted fields are omitted —
    the safe default.
    """

    internal_fields: tuple[str, ...] = ()
    ownership_field: str | None = None

    def get_fields(self):
        fields = super().get_fields()
        user = _acting_user(self.context)
        if not can_view_internal_notes(user):
            for name in self.internal_fields:
                fields.pop(name, None)
        if self.ownership_field and not can_view_ownership(user):
            fields.pop(self.ownership_field, None)
        return fields


class OwnerPersonSerializer(serializers.ModelSerializer):
    """Minimal owner identity — ``id`` and ``full_name`` only.

    Every other ``Person`` field (``national_id``, ``phone``, ``email``, names,
    address, …) is deliberately excluded from Stage 1 responses.
    """

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = Person
        fields = ["id", "full_name"]


class OwnershipNestedSerializer(_RoleAwareSerializerMixin, serializers.ModelSerializer):
    """A single ownership share — exposed only to the ownership roles."""

    person = OwnerPersonSerializer(read_only=True)
    internal_fields = ("remarks",)

    class Meta:
        model = ParcelOwnership
        fields = ["id", "person", "ownership_share_percent", "remarks"]


class BuildingListSerializer(_RoleAwareSerializerMixin, serializers.ModelSerializer):
    """Lean building representation for the building list."""

    land_parcel_id = serializers.IntegerField(read_only=True)
    land_parcel_local_reference = serializers.CharField(
        source="land_parcel.local_reference", read_only=True
    )

    class Meta:
        model = Building
        fields = [
            "id",
            "land_parcel_id",
            "land_parcel_local_reference",
            "local_reference",
            "name",
            "number_of_floors",
            "created_at",
        ]


class BuildingDetailSerializer(_RoleAwareSerializerMixin, serializers.ModelSerializer):
    """Full building representation (building detail and nested parcel detail)."""

    land_parcel_id = serializers.IntegerField(read_only=True)
    land_parcel_local_reference = serializers.CharField(
        source="land_parcel.local_reference", read_only=True
    )
    internal_fields = ("notes",)

    class Meta:
        model = Building
        fields = [
            "id",
            "land_parcel_id",
            "land_parcel_local_reference",
            "local_reference",
            "name",
            "description",
            "number_of_floors",
            "notes",
            "created_at",
            "updated_at",
        ]


class RelationshipNestedSerializer(_RoleAwareSerializerMixin, serializers.ModelSerializer):
    """Parcel-to-parcel history (transfer / subdivision / merger)."""

    source_parcel = serializers.PrimaryKeyRelatedField(read_only=True)
    result_parcel = serializers.PrimaryKeyRelatedField(read_only=True)
    relationship_type_display = serializers.CharField(
        source="get_relationship_type_display", read_only=True
    )
    application = serializers.IntegerField(source="application_id", read_only=True)
    application_reference = serializers.SerializerMethodField()
    internal_fields = ("remarks",)

    class Meta:
        model = ParcelRelationship
        fields = [
            "id",
            "source_parcel",
            "result_parcel",
            "relationship_type",
            "relationship_type_display",
            "application",
            "application_reference",
            "remarks",
            "created_at",
        ]

    def get_application_reference(self, obj: ParcelRelationship) -> str | None:
        return obj.application.reference_number if obj.application_id else None


class BoundaryReferenceNestedSerializer(_RoleAwareSerializerMixin, serializers.ModelSerializer):
    """A parcel's boundary reference to a neighbour or a textual reference."""

    land_parcel = serializers.IntegerField(source="land_parcel_id", read_only=True)
    neighboring_parcel = serializers.IntegerField(
        source="neighboring_parcel_id", read_only=True
    )
    neighboring_parcel_reference = serializers.SerializerMethodField()
    internal_fields = ("reference_description",)

    class Meta:
        model = ParcelBoundaryReference
        fields = [
            "id",
            "land_parcel",
            "neighboring_parcel",
            "neighboring_parcel_reference",
            "direction_or_side",
            "reference_description",
            "created_at",
        ]

    def get_neighboring_parcel_reference(self, obj: ParcelBoundaryReference) -> str | None:
        neighbor = obj.neighboring_parcel
        return neighbor.local_reference if neighbor is not None else None


class ApplicationParcelNestedSerializer(_RoleAwareSerializerMixin, serializers.ModelSerializer):
    """The application↔parcel bridge, reused read-only (no link is created)."""

    application = serializers.IntegerField(source="application_id", read_only=True)
    application_reference = serializers.CharField(
        source="application.reference_number", read_only=True
    )
    internal_fields = ("remarks",)

    class Meta:
        model = ApplicationParcel
        fields = ["id", "application", "application_reference", "remarks"]


class ParcelListSerializer(_RoleAwareSerializerMixin, serializers.ModelSerializer):
    """Lean parcel representation for the parcel list."""

    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = LandParcel
        fields = [
            "id",
            "local_reference",
            "official_land_id",
            "status",
            "status_display",
            "recorded_area_sqm",
            "created_at",
        ]


class ParcelDetailSerializer(_RoleAwareSerializerMixin, serializers.ModelSerializer):
    """Full parcel representation with nested read-only sub-resources.

    Internal notes are omitted for the surveyor and the ``ownerships`` key is
    omitted entirely (not returned empty) for any non-ownership role.
    """

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    buildings = serializers.SerializerMethodField()
    ownerships = serializers.SerializerMethodField()
    outgoing_relationships = serializers.SerializerMethodField()
    incoming_relationships = serializers.SerializerMethodField()
    boundary_references = serializers.SerializerMethodField()
    application_parcels = serializers.SerializerMethodField()
    internal_fields = ("notes",)
    ownership_field = "ownerships"

    class Meta:
        model = LandParcel
        fields = [
            "id",
            "local_reference",
            "official_land_id",
            "status",
            "status_display",
            "recorded_area_sqm",
            "confirmed_at",
            "notes",
            "created_at",
            "updated_at",
            "buildings",
            "ownerships",
            "outgoing_relationships",
            "incoming_relationships",
            "boundary_references",
            "application_parcels",
        ]

    def _nested(self, serializer_class, queryset):
        return serializer_class(queryset, many=True, context=self.context).data

    def get_buildings(self, obj: LandParcel):
        return self._nested(BuildingDetailSerializer, obj.buildings.all())

    def get_ownerships(self, obj: LandParcel):
        # Only reached when the role may see ownership; the field is otherwise
        # removed in ``get_fields`` (never returned, not even empty).
        return self._nested(OwnershipNestedSerializer, obj.ownerships.all())

    def get_outgoing_relationships(self, obj: LandParcel):
        return self._nested(
            RelationshipNestedSerializer, obj.outgoing_relationships.all()
        )

    def get_incoming_relationships(self, obj: LandParcel):
        return self._nested(
            RelationshipNestedSerializer, obj.incoming_relationships.all()
        )

    def get_boundary_references(self, obj: LandParcel):
        return self._nested(
            BoundaryReferenceNestedSerializer, obj.boundary_references.all()
        )

    def get_application_parcels(self, obj: LandParcel):
        return self._nested(
            ApplicationParcelNestedSerializer, obj.application_parcels.all()
        )
