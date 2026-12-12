from django.contrib import admin

from .models import (
    Application,
    ApplicationParticipant,
    ApplicationType,
    AuthorizedRepresentative,
)


@admin.register(ApplicationType)
class ApplicationTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "requires_survey")
    list_filter = ("is_active", "requires_survey")
    search_fields = ("name", "code")


class ApplicationParticipantInline(admin.TabularInline):
    model = ApplicationParticipant
    extra = 0


class AuthorizedRepresentativeInline(admin.TabularInline):
    model = AuthorizedRepresentative
    extra = 0


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("reference_number", "application_type", "channel", "status", "created_at")
    list_filter = ("status", "channel", "application_type")
    search_fields = ("reference_number", "participants__person__last_name")
    readonly_fields = ("reference_number", "created_at", "updated_at")
    inlines = [ApplicationParticipantInline, AuthorizedRepresentativeInline]


@admin.register(ApplicationParticipant)
class ApplicationParticipantAdmin(admin.ModelAdmin):
    list_display = ("application", "person", "participant_role", "is_primary")
    list_filter = ("participant_role", "is_primary")
    search_fields = ("application__reference_number", "person__last_name")


@admin.register(AuthorizedRepresentative)
class AuthorizedRepresentativeAdmin(admin.ModelAdmin):
    list_display = ("application", "person", "relationship_type")
    search_fields = ("application__reference_number", "person__last_name")
