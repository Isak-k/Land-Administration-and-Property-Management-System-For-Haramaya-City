from django.contrib import admin

from .models import ApplicationDocument, DocumentRequirement, SupportingDocument


@admin.register(DocumentRequirement)
class DocumentRequirementAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "application_type", "is_mandatory", "is_active")
    list_filter = ("is_mandatory", "requires_original_verification", "is_active", "application_type")
    search_fields = ("name", "code")


@admin.register(SupportingDocument)
class SupportingDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "original_filename", "uploaded_by", "created_at")
    search_fields = ("title", "original_filename", "checksum_sha256")


@admin.register(ApplicationDocument)
class ApplicationDocumentAdmin(admin.ModelAdmin):
    list_display = ("application", "document_requirement", "verification_status", "original_seen")
    list_filter = ("verification_status", "original_seen")
    search_fields = ("application__reference_number",)
