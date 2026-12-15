import pytest
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction

from contacts.models import Contact


def make(email, owner=None, **kw):
    return Contact.objects.create(first_name="A", last_name="B", email=email, sales_exec=owner, **kw)


def test_duplicate_email_case_insensitive_rejected(users):
    make("a@x.com", users["bde1"])
    with pytest.raises(IntegrityError), transaction.atomic():
        make(" A@X.com", users["bde2"])


def test_bde_sees_only_own_contacts(users):
    c1 = make("1@x.com", users["bde1"])
    make("2@x.com", users["bde2"])
    assert list(Contact.objects.visible_to(users["bde1"])) == [c1]


def test_sales_head_and_admin_see_all(users):
    make("1@x.com", users["bde1"])
    make("2@x.com", users["bde2"])
    assert Contact.objects.visible_to(users["head"]).count() == 2
    assert Contact.objects.visible_to(users["admin"]).count() == 2


def test_sales_manager_filled_from_exec_manager(users):
    c = make("1@x.com", users["bde1"])
    assert c.sales_manager == users["head"]


def test_fields_normalised_on_save(users):
    c = make("Z@X.com", users["bde1"], mobile="98765 43210", linkedin_url="linkedin.com/in/z/")
    c.refresh_from_db()
    assert c.email == "z@x.com" and c.mobile == "+919876543210"
    assert c.linkedin_url == "https://www.linkedin.com/in/z"


def test_soft_deleted_hidden_and_email_reusable(users):
    c = make("1@x.com", users["bde1"])
    c.soft_delete(users["admin"])
    assert Contact.objects.visible_to(users["admin"]).count() == 0
    make("1@x.com", users["bde1"])  # allowed again


def test_bde_and_head_cannot_soft_delete(users):
    c = make("1@x.com", users["bde1"])
    for who in ("bde1", "head"):
        with pytest.raises(PermissionDenied):
            c.soft_delete(users[who])


def test_ist_autofilled(users):
    c = make("1@x.com", users["bde1"])
    assert c.ist is not None
