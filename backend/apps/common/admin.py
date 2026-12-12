from django.contrib import admin

from .models import Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("category_type", "code", "name", "is_active", "updated_at")
    list_filter = ("category_type", "is_active")
    search_fields = ("code", "name", "description")
