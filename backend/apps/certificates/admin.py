from django.contrib import admin

from .models import Certificate, CertificateDelivery


class CertificateDeliveryInline(admin.TabularInline):
    model = CertificateDelivery
    extra = 0


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = (
        "official_certificate_number",
        "application",
        "land_parcel",
        "status",
        "received_at",
    )
    list_filter = ("status",)
    search_fields = (
        "official_certificate_number",
        "application__reference_number",
        "land_parcel__official_land_id",
        "land_parcel__local_reference",
    )
    inlines = [CertificateDeliveryInline]


@admin.register(CertificateDelivery)
class CertificateDeliveryAdmin(admin.ModelAdmin):
    list_display = ("certificate", "printed_by", "delivered_to", "delivered_at")
    search_fields = ("certificate__official_certificate_number",)
