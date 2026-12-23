"""URL wiring for the land / parcel read API (mounted under ``/api/``)."""

from rest_framework.routers import SimpleRouter

from apps.land.views import BuildingViewSet, ParcelViewSet

router = SimpleRouter()
router.register("parcels", ParcelViewSet, basename="parcel")
router.register("buildings", BuildingViewSet, basename="building")

urlpatterns = router.urls
