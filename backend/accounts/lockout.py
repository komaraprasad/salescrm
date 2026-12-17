"""Limit password guessing: after MAX_FAILURES wrong passwords, a username can't log in until WINDOW has passed.

Counted per username, not per address, because the address a visitor reports can be faked. It is stored in the database
so it survives restarts, and it covers both /login/ and /admin/login/ because it is an authentication backend.
"""
from datetime import timedelta

from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.exceptions import PermissionDenied
from django.dispatch import receiver
from django.utils import timezone

MAX_FAILURES = 10
WINDOW = timedelta(minutes=15)


def _key(username):
    return str(username or "").strip().lower()[:150]


def is_locked(username):
    from .models import LoginFailure

    return LoginFailure.objects.filter(username=_key(username), at__gt=timezone.now() - WINDOW).count() >= MAX_FAILURES


class LockoutBackend:
    """Listed before ModelBackend. PermissionDenied stops Django from trying the password at all."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username and is_locked(username):
            raise PermissionDenied
        return None


@receiver(user_login_failed)
def remember_failure(sender, credentials, **kwargs):
    from .models import LoginFailure

    username = _key(credentials.get("username"))
    LoginFailure.objects.filter(at__lte=timezone.now() - WINDOW).delete()  # nothing older is needed
    if username and not is_locked(username):  # tries during a lock don't extend it
        LoginFailure.objects.create(username=username)


@receiver(user_logged_in)
def forget_failures(sender, user, **kwargs):
    from .models import LoginFailure

    LoginFailure.objects.filter(username=_key(user.get_username())).delete()
