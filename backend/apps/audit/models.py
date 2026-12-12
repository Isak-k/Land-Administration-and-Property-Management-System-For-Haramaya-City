"""Immutable activity history.

Ordinary users must not edit or delete audit rows. Django's default change and
delete permissions are omitted from the model; admin also disables those
actions.
"""

from django.conf import settings
from django.db import models


class ActivityLog(models.Model):
    """A single auditable business action."""

    occurred_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="activity_logs",
        help_text="Null for unauthenticated or system-generated events.",
    )
    action = models.CharField(max_length=128, db_index=True)
    entity_type = models.CharField(max_length=128, db_index=True)
    entity_id = models.CharField(max_length=64, blank=True)
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-occurred_at"]
        verbose_name = "activity log"
        verbose_name_plural = "activity logs"
        default_permissions = ("add", "view")
        indexes = [
            models.Index(fields=["entity_type", "entity_id"], name="activity_entity_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.action} {self.entity_type}#{self.entity_id}"
