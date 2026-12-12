"""Helpers for generating human-readable, unique business references."""

import uuid
from datetime import datetime

from django.utils import timezone


def generate_reference(prefix: str, *, at: datetime | None = None) -> str:
    """Return a reference such as ``APP-2026-9F3A1C2B``.

    Uses a random suffix so it is unique without requiring a database sequence.
    Official identifiers assigned by the central authority are never generated
    here.
    """
    moment = at or timezone.now()
    return f"{prefix}-{moment:%Y}-{uuid.uuid4().hex[:8].upper()}"
