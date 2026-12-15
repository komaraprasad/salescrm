from django.conf import settings
from django.db import models
from django.utils import timezone

from accounts.roles import can_see_all


class Stage(models.Model):
    name = models.CharField(max_length=60, unique=True)
    order = models.PositiveSmallIntegerField(default=0)
    is_won = models.BooleanField(default=False)
    is_lost = models.BooleanField(default=False)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name


class DealQuerySet(models.QuerySet):
    def visible_to(self, user):
        qs = self.filter(contact__deleted_at__isnull=True)
        return qs if can_see_all(user) else qs.filter(contact__sales_exec=user)


class Deal(models.Model):
    contact = models.ForeignKey("contacts.Contact", on_delete=models.CASCADE, related_name="deals")
    title = models.CharField(max_length=200)
    value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    stage = models.ForeignKey(Stage, on_delete=models.PROTECT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="deals")
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    objects = DealQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.title

    def move_to(self, stage):
        self.stage = stage
        self.closed_at = timezone.now() if (stage.is_won or stage.is_lost) else None
        self.save()
