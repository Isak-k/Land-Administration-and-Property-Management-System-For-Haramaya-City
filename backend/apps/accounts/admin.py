from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Person, Role, UserAccount


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("first_name", "middle_name", "last_name", "national_id", "phone", "email")
    list_filter = ("sex",)
    search_fields = ("first_name", "middle_name", "last_name", "national_id", "phone", "email")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_system", "updated_at")
    list_filter = ("is_system",)
    search_fields = ("name", "code")


@admin.register(UserAccount)
class UserAccountAdmin(BaseUserAdmin):
    list_display = ("email", "person", "role", "is_staff", "is_active")
    list_filter = ("is_staff", "is_active", "role")
    search_fields = ("email", "person__first_name", "person__last_name")
    ordering = ("email",)
    filter_horizontal = ("groups", "user_permissions")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("person", "role")}),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "password1", "password2", "role", "is_staff", "is_active"),
            },
        ),
    )
