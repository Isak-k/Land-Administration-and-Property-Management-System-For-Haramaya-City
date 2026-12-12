"""Lightweight operational endpoints.

These do not expose settings, versions or secrets; they only report liveness and
whether the database is reachable.
"""

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def health(request):
    """Liveness probe: the process is up and serving requests."""
    return JsonResponse({"status": "ok"})


@require_GET
def readiness(request):
    """Readiness probe: dependencies (database) are reachable."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # pragma: no cover - depends on live infrastructure
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ready"})
