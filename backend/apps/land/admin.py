from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import (
    ApplicationParcel,
    Building,
    LandParcel,
    ParcelBoundaryReference,
    ParcelOwnership,
    ParcelRelationship,
)


class ParcelOwnershipInline(admin.TabularInline):
    model = ParcelOwnership
    extra = 0


class BuildingInline(admin.TabularInline):
    model = Building
    extra = 0


@admin.register(LandParcel)
class LandParcelAdmin(GISModelAdmin):
    list_display = ("local_reference", "official_land_id", "status", "recorded_area_sqm")
    list_filter = ("status",)
    search_fields = ("local_reference", "official_land_id")
    readonly_fields = ("created_at", "updated_at")
    inlines = [ParcelOwnershipInline, BuildingInline]


@admin.register(ApplicationParcel)
class ApplicationParcelAdmin(admin.ModelAdmin):
    list_display = ("application", "land_parcel")
    search_fields = ("application__reference_number", "land_parcel__local_reference")


@admin.register(ParcelOwnership)
class ParcelOwnershipAdmin(admin.ModelAdmin):
    list_display = ("land_parcel", "person", "ownership_share_percent")
    search_fields = ("land_parcel__local_reference", "person__last_name", "person__national_id")


@admin.register(Building)
class BuildingAdmin(GISModelAdmin):
    list_display = ("name", "local_reference", "land_parcel", "number_of_floors")
    search_fields = ("name", "local_reference", "land_parcel__local_reference")


@admin.register(ParcelRelationship)
class ParcelRelationshipAdmin(admin.ModelAdmin):
    list_display = ("source_parcel", "result_parcel", "relationship_type", "application")
    list_filter = ("relationship_type",)


@admin.register(ParcelBoundaryReference)
class ParcelBoundaryReferenceAdmin(admin.ModelAdmin):
    list_display = ("land_parcel", "neighboring_parcel", "direction_or_side")
