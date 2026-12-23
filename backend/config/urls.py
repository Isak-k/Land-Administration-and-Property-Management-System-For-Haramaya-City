"""Project URL configuration.

Phase 1 exposed the Django admin and health/readiness probes. Phase 2 adds the
session-authentication, personnel and reference-data APIs under ``/api/``.
"""

from django.contrib import admin
from django.urls import include, path

from apps.common.views import health, readiness

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/health/ready/", readiness, name="readiness"),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.common.urls")),
    path("api/", include("apps.applications.urls")),
    path("api/", include("apps.documents.urls")),
    path("api/", include("apps.surveying.urls")),
    path("api/", include("apps.appointments.urls")),
    path("api/", include("apps.land.urls")),
]
