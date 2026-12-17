from django.contrib.auth.models import AbstractUser
from django.db import models

from .roles import Role


class User(AbstractUser):
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.BDE)
    manager = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="reports"
    )

    def __str__(self):
        return self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        if self._state.adding and self.is_superuser and self.role != Role.ADMIN:
            self.role = Role.ADMIN  # `createsuperuser` makes Admin-role users
        # Role is the source of truth for staff/superuser, so demoting an Admin really demotes them.
        self.is_staff = self.is_superuser = self.role == Role.ADMIN
        super().save(*args, **kwargs)


class LoginFailure(models.Model):
    """One wrong password, kept only long enough to limit guessing (see lockout.py)."""
    username = models.CharField(max_length=150, db_index=True)  # lower case; may not be a real user
    at = models.DateTimeField(auto_now_add=True, db_index=True)
