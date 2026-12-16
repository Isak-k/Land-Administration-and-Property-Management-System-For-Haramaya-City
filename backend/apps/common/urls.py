"""URL wiring for shared reference-data APIs (mounted under ``/api/``)."""

from rest_framework.routers import SimpleRouter

from apps.common.views import CategoryViewSet

router = SimpleRouter()
router.register("categories", CategoryViewSet, basename="category")

urlpatterns = router.urls
