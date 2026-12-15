from django.conf import settings
from django.db import models

from accounts.roles import can_see_all


class ActivityQuerySet(models.QuerySet):
    def visible_to(self, user):
        qs = self.filter(contact__deleted_at__isnull=True)
        return qs if can_see_all(user) else qs.filter(contact__sales_exec=user)


class Activity(models.Model):
    KINDS = [("note", "Note"), ("call", "Call"), ("task", "Task")]
    kind = models.CharField(max_length=10, choices=KINDS, default="note")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.CASCADE, related_name="activities")
    deal = models.ForeignKey("pipeline.Deal", null=True, blank=True, on_delete=models.SET_NULL, related_name="activities")
    body = models.TextField()
    due_at = models.DateTimeField(null=True, blank=True)
    done = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ActivityQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "activities"
