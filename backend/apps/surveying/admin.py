from django.contrib import admin

from .models import GISFile, SurveyTask


class GISFileInline(admin.TabularInline):
    model = GISFile
    extra = 0


@admin.register(SurveyTask)
class SurveyTaskAdmin(admin.ModelAdmin):
    list_display = ("application", "assigned_surveyor", "scheduled_date", "status")
    list_filter = ("status",)
    search_fields = ("application__reference_number",)
    inlines = [GISFileInline]


@admin.register(GISFile)
class GISFileAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "file_type", "survey_task", "land_parcel", "created_at")
    list_filter = ("file_type",)
    search_fields = ("original_filename", "checksum_sha256")
