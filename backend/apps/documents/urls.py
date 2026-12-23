"""URL wiring for document-management APIs (mounted under ``/api/``).

The requirement catalogue is registered before the document resource so the
``/api/documents/requirements/`` prefix wins over the ``/api/documents/{pk}/``
detail route of the same router.
"""

from rest_framework.routers import SimpleRouter

from apps.documents.views import (
    ApplicationDocumentViewSet,
    DocumentRequirementViewSet,
)

router = SimpleRouter()
router.register(
    "documents/requirements",
    DocumentRequirementViewSet,
    basename="document-requirement",
)
router.register("documents", ApplicationDocumentViewSet, basename="document")

urlpatterns = router.urls
