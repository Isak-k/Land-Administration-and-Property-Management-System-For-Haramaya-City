from django.contrib import admin

from .models import AppointmentSchedule, AppointmentSlot, OfficeAppointment


class AppointmentSlotInline(admin.TabularInline):
    model = AppointmentSlot
    extra = 0


@admin.register(AppointmentSchedule)
class AppointmentScheduleAdmin(admin.ModelAdmin):
    list_display = ("name", "office_location", "start_time", "end_time", "is_active", "effective_from")
    list_filter = ("is_active",)
    inlines = [AppointmentSlotInline]


@admin.register(AppointmentSlot)
class AppointmentSlotAdmin(admin.ModelAdmin):
    list_display = ("schedule", "date", "start_time", "end_time", "capacity", "booked_count")
    list_filter = ("date", "schedule")
    search_fields = ("schedule__name",)


@admin.register(OfficeAppointment)
class OfficeAppointmentAdmin(admin.ModelAdmin):
    list_display = ("application", "slot", "status", "booked_by", "created_at")
    list_filter = ("status",)
    search_fields = ("application__reference_number",)
