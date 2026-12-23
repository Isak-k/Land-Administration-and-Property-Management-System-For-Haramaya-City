"""URL wiring for survey-management APIs (mounted under ``/api/``)."""

from rest_framework.routers import SimpleRouter

from apps.surveying.views import SurveyTaskViewSet

router = SimpleRouter()
router.register("surveys", SurveyTaskViewSet, basename="survey")

urlpatterns = router.urls
