from django.contrib import admin

from .models import GISFile, SurveyTask

# Survey tasks are created, scheduled, reassigned and advanced exclusively
# through the audited API + workflow service (``apps.surveying.workflow``), which
# enforce the role/ownership rules and write the append-only audit trail. To keep
# the admin from becoming an unaudited side door, every field is inspection-only
# and create/change/delete are disabled; listing, searching, filtering and
# viewing remain available.
_SURVEY_TASK_FIELDS = (
    "application",
    "assigned_surveyor",
    "scheduled_date",
    "status",
    "instructions",
    "submitted_at",
    "reviewed_by",
    "reviewed_at",
    "review_remarks",
    "created_at",
    "updated_at",
)

# GIS deliverables have no safe audited edit/delete workflow in the admin, so
# the inline and the standalone admin expose them for inspection only.
_GIS_FILE_FIELDS = (
    "survey_task",
    "land_parcel",
    "file",
    "file_type",
    "original_filename",
    "checksum_sha256",
    "uploaded_by",
    "notes",
    "created_at",
    "updated_at",
)


class GISFileInline(admin.TabularInline):
    model = GISFile
    extra = 0
    can_delete = False
    readonly_fields = _GIS_FILE_FIELDS

    def has_add_permission(self, request, obj=None):
        # Files are uploaded through the authorization-checked API, never added
        # here, so a row cannot be created (or replaced) outside that path.
        return False


@admin.register(SurveyTask)
class SurveyTaskAdmin(admin.ModelAdmin):
    list_display = ("application", "assigned_surveyor", "scheduled_date", "status")
    list_filter = ("status",)
    search_fields = ("application__reference_number",)
    inlines = [GISFileInline]
    readonly_fields = _SURVEY_TASK_FIELDS

    def has_add_permission(self, request):
        # Tasks are created through the audited API, never here.
        return False

    def has_change_permission(self, request, obj=None):
        # Inspection only (Django renders the change page read-only when the
        # view permission is held but change permission is not). Scheduling,
        # reassignment and lifecycle moves go through the audited API/workflow.
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(GISFile)
class GISFileAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "file_type", "survey_task", "land_parcel", "created_at")
    list_filter = ("file_type",)
    search_fields = ("original_filename", "checksum_sha256")
    readonly_fields = _GIS_FILE_FIELDS

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        # Inspection only (Django renders the change page read-only when the
        # view permission is held but change permission is not).
        return False

    def has_delete_permission(self, request, obj=None):
        return False
