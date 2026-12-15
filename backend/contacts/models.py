from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from accounts.roles import can_delete, can_see_all

from .normalize import (
    normalize_email,
    normalize_linkedin,
    normalize_phone,
    normalize_website,
)

CURRENCIES = [(c, c) for c in ("INR", "USD", "EUR", "GBP", "AED", "SGD", "AUD", "CAD")]


class Campaign(models.Model):
    name = models.CharField(max_length=120, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Location(models.Model):
    name = models.CharField(max_length=120, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ContactQuerySet(models.QuerySet):
    def visible_to(self, user):
        qs = self.filter(deleted_at__isnull=True)
        if can_see_all(user):
            return qs
        return qs.filter(sales_exec=user)


class Contact(models.Model):
    account_name = models.CharField(max_length=255, blank=True)
    company = models.CharField(max_length=255, blank=True)
    first_name = models.CharField(max_length=120, blank=True)
    last_name = models.CharField(max_length=120, blank=True)
    email = models.CharField(max_length=254)
    alt_email = models.CharField(max_length=254, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    mobile = models.CharField(max_length=32, blank=True)
    alternate_mobile = models.CharField(max_length=32, blank=True)
    linkedin_url = models.CharField(max_length=300, blank=True)
    designation = models.CharField(max_length=200, blank=True)
    company_website = models.CharField(max_length=300, blank=True)
    location = models.ForeignKey(Location, null=True, blank=True, on_delete=models.SET_NULL)
    company_linkedin_url = models.CharField(max_length=300, blank=True)
    currency = models.CharField(max_length=3, choices=CURRENCIES, blank=True)
    comment = models.TextField(blank=True)
    sales_exec = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="contacts"
    )
    sales_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_contacts"
    )
    ist = models.DateTimeField(auto_now_add=True, help_text="Created at (India time)")
    campaign = models.ForeignKey(Campaign, null=True, blank=True, on_delete=models.SET_NULL)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = ContactQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["email"], condition=Q(deleted_at__isnull=True), name="uniq_active_contact_email"
            )
        ]
        indexes = [
            models.Index(fields=["sales_exec", "deleted_at"]),
            models.Index(fields=["campaign"]),
            models.Index(fields=["ist"]),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name} <{self.email}>".strip()

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def normalise(self):
        """Clean every field in place. Raises ValidationError with per-field messages."""
        errors = {}
        for field, fn in (
            ("email", normalize_email),
            ("alt_email", normalize_email),
            ("phone", normalize_phone),
            ("mobile", normalize_phone),
            ("alternate_mobile", normalize_phone),
            ("linkedin_url", normalize_linkedin),
            ("company_linkedin_url", normalize_linkedin),
            ("company_website", normalize_website),
        ):
            try:
                setattr(self, field, fn(getattr(self, field)))
            except ValueError as exc:
                errors[field] = str(exc)
        if not self.email and "email" not in errors:
            errors["email"] = "Email is required."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.normalise()
        if self.sales_exec_id and not self.sales_manager_id:
            self.sales_manager_id = self.sales_exec.manager_id
        super().save(*args, **kwargs)

    def soft_delete(self, actor):
        if not can_delete(actor):
            raise PermissionDenied("Only Admin can delete contacts.")
        self.deleted_at = timezone.now()
        super().save(update_fields=["deleted_at"])
