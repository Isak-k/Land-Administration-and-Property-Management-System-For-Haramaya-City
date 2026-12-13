"""Append-only audit helpers.

``ActivityLog`` is immutable: the model restricts permissions to add/view and
its admin disables change/delete. This module only ever *creates* rows. Never
call ``update()`` or ``delete()`` on ``ActivityLog``.
"""

from __future__ import annotations

from apps.audit.models import ActivityLog


def log_activity(
    actor,
    action: str,
    entity_type: str,
    *,
    entity_id=None,
    application=None,
    details: dict | None = None,
) -> ActivityLog:
    """Record one auditable action.

    ``actor`` may be ``None`` (or an anonymous user) for system/unauthenticated
    events such as a failed login.
    """
    if actor is not None and not getattr(actor, "is_authenticated", False):
        actor = None

    return ActivityLog.objects.create(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id="" if entity_id is None else str(entity_id),
        application=application,
        details=details or {},
    )
