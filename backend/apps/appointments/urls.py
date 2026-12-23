"""URL wiring for appointment APIs (mounted under ``/api/``)."""

from rest_framework.routers import SimpleRouter

from apps.appointments.views import AppointmentViewSet

router = SimpleRouter()
router.register("appointments", AppointmentViewSet, basename="appointment")

urlpatterns = router.urls
