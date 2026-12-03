from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    ACTIONS = [(a, a) for a in ("create", "update", "delete", "import", "export")]
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=10, choices=ACTIONS)
    model = models.CharField(max_length=40)
    object_id = models.CharField(max_length=40, blank=True)
    changes = models.JSONField(default=dict)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["model", "object_id"])]
