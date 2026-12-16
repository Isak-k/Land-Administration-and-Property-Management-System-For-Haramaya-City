"""URL wiring for application reference-data APIs (mounted under ``/api/``)."""

from rest_framework.routers import SimpleRouter

from apps.applications.views import ApplicationTypeViewSet

router = SimpleRouter()
router.register("application-types", ApplicationTypeViewSet, basename="application-type")

urlpatterns = router.urls
