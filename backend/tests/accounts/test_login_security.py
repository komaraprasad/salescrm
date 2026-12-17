"""Change-password page for every role, and the limit on wrong login attempts."""
from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.lockout import MAX_FAILURES, WINDOW
from accounts.models import LoginFailure

NEW = "a-Long-new-pass-77"


def login(client, username="bde1", password="pw", url="/login/"):
    return client.post(url, {"username": username, "password": password})


@pytest.mark.parametrize("who", ["admin", "head", "sde", "bde1"])
def test_every_role_can_change_own_password(client, users, who):
    user = users[who]
    client.force_login(user)
    assert b"Change password" in client.get("/").content
    assert client.get("/password/").status_code == 200
    r = client.post("/password/", {"old_password": "pw", "new_password1": NEW, "new_password2": NEW}, follow=True)
    assert b"password has been changed" in r.content  # still logged in afterwards
    user.refresh_from_db()
    assert user.check_password(NEW)


def test_wrong_old_password_is_refused(client, users):
    client.force_login(users["bde1"])
    r = client.post("/password/", {"old_password": "nope", "new_password1": NEW, "new_password2": NEW})
    assert r.status_code == 200
    users["bde1"].refresh_from_db()
    assert users["bde1"].check_password("pw")


def test_password_page_needs_login(client, db):
    assert client.get("/password/").url.startswith("/login/")


def test_wrong_password_message(client, users):
    assert b"Wrong username or password." in login(client, password="bad").content


@pytest.mark.parametrize("url", ["/login/", "/admin/login/"])
def test_locked_after_too_many_failures(client, users, url):
    for _ in range(MAX_FAILURES):
        login(client, "admin", "bad", url)
    login(client, "admin", "pw", url)  # correct password, but locked
    assert "_auth_user_id" not in client.session
    assert b"Too many wrong passwords" in login(client, "admin", "pw").content


def test_lock_is_per_username_and_ignores_case(client, users):
    for _ in range(MAX_FAILURES):
        login(client, "BDE1", "bad")
    login(client, "bde1")
    assert "_auth_user_id" not in client.session
    assert login(client, "bde2").status_code == 302


def test_lock_expires_and_tries_while_locked_do_not_extend_it(client, users):
    for _ in range(MAX_FAILURES + 5):
        login(client, password="bad")
    assert LoginFailure.objects.count() == MAX_FAILURES
    LoginFailure.objects.update(at=timezone.now() - WINDOW - timedelta(seconds=1))
    assert login(client).status_code == 302


def test_successful_login_resets_the_count(client, users):
    for _ in range(MAX_FAILURES - 1):
        login(client, password="bad")
    assert login(client).status_code == 302
    assert not LoginFailure.objects.exists()
