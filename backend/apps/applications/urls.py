"""URL wiring for application APIs (mounted under ``/api/``).

Preserves the existing ``application-types`` reference endpoint and adds the
application lifecycle plus participant/representative management routes.
"""

from rest_framework.routers import SimpleRouter

from apps.applications.views import (
    ApplicationParticipantViewSet,
    ApplicationTypeViewSet,
    ApplicationViewSet,
    AuthorizedRepresentativeViewSet,
)

router = SimpleRouter()
router.register("application-types", ApplicationTypeViewSet, basename="application-type")
router.register("applications", ApplicationViewSet, basename="application")
router.register(
    "application-participants",
    ApplicationParticipantViewSet,
    basename="application-participant",
)
router.register(
    "application-representatives",
    AuthorizedRepresentativeViewSet,
    basename="application-representative",
)

urlpatterns = router.urls
