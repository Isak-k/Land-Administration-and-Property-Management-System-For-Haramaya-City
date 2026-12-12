"""Project URL configuration.

Phase 1 exposes only the Django admin and a lightweight health/readiness probe.
Business API endpoints are added in later phases.
"""

from django.contrib import admin
from django.urls import path

from apps.common.views import health, readiness

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/health/ready/", readiness, name="readiness"),
]
