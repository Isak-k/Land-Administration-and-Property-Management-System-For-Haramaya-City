from django.contrib import admin

from .models import CentralSubmission, CorrectionRequest


class CorrectionRequestInline(admin.TabularInline):
    model = CorrectionRequest
    extra = 0


@admin.register(CentralSubmission)
class CentralSubmissionAdmin(admin.ModelAdmin):
    list_display = ("application", "status", "exchange_reference", "submitted_at")
    list_filter = ("status",)
    search_fields = ("application__reference_number", "exchange_reference")
    inlines = [CorrectionRequestInline]


@admin.register(CorrectionRequest)
class CorrectionRequestAdmin(admin.ModelAdmin):
    list_display = ("central_submission", "status", "raised_at", "resolved_at")
    list_filter = ("status",)
