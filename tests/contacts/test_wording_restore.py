"""Singular/plural counts, contact page title fallbacks, and the admin Restore action."""
import json

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse
from django.utils import timezone

from contacts.models import Contact
from pipeline.models import Deal, Stage


def msgs(response):
    return [str(m) for m in get_messages(response.wsgi_request)]


# ---------- 1. singular / plural ----------

def test_list_count_singular_and_plural(client, users):
    Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    client.force_login(users["head"])
    html = client.get(reverse("contact_list")).content.decode()
    assert "1 contact<" in html and "1 contacts" not in html
    assert "All 1 matching contact<" in html
    Contact.objects.create(email="b@x.com", sales_exec=users["bde1"])
    html = client.get(reverse("contact_list")).content.decode()
    assert "2 contacts<" in html and "All 2 matching contacts<" in html


def test_bulk_messages_singular_and_plural(client, users):
    a = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    b = Contact.objects.create(email="b@x.com", sales_exec=users["bde1"])
    client.force_login(users["admin"])
    r = client.post(reverse("bulk_action"), {"action": "assign", "ids": [a.pk], "owner": users["bde2"].pk})
    assert any(m.startswith("1 contact assigned to") for m in msgs(r))
    r = client.post(reverse("bulk_action"), {"action": "assign", "ids": [a.pk, b.pk], "owner": users["bde2"].pk})
    assert any(m.startswith("2 contacts assigned to") for m in msgs(r))
    r = client.post(reverse("bulk_action"), {"action": "delete", "ids": [a.pk]})
    assert "1 contact deleted." in msgs(r)
    c = Contact.objects.create(email="c@x.com", sales_exec=users["bde1"])
    r = client.post(reverse("bulk_action"), {"action": "delete", "ids": [b.pk, c.pk]})
    assert "2 contacts deleted." in msgs(r)


def test_import_result_labels_singular(client, users):
    import io
    client.force_login(users["head"])
    f = io.BytesIO(b"Email,Mobile\none@x.com,9876543210\nbad,\n")
    f.name = "one.csv"
    html = client.post(reverse("contact_import"), {"file": f}).content.decode()
    for label in ("rows read", "contact added", "row rejected", "duplicates skipped"):  # 2 read, 1 added, 1 rejected, 0 dupes
        assert f"</b>{label}</div>" in html, label
    assert "First 1 rejected row<" in html


def test_reports_labels_singular(client, users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    Deal.objects.create(contact=c, title="W", stage=Stage.objects.get(name="Won"))
    Deal.objects.create(contact=c, title="N", stage=Stage.objects.get(name="New"))
    client.force_login(users["head"])
    html = client.get(reverse("reports")).content.decode()
    assert "</b>deal won</div>" in html and "</b>deals lost</div>" in html and "</b>open deal</div>" in html


# ---------- 2. page title fallbacks ----------

@pytest.mark.parametrize("kw, expected", [
    ({"first_name": "Asha", "last_name": "Rao"}, "Asha Rao · CRM"),
    ({}, "a@x.com · CRM"),
])
def test_detail_title_fallbacks(client, users, kw, expected):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"], **kw)
    client.force_login(users["head"])
    html = client.get(reverse("contact_detail", args=[c.pk])).content.decode()
    assert f"<title>{expected}</title>" in html


def test_title_falls_back_to_company_then_contact(client, users):
    from django.template import Context, Template
    tpl = Template('{% include "contacts/_title.html" %}')
    assert tpl.render(Context({"c": Contact(company="Acme")})).strip() == "Acme"
    assert tpl.render(Context({"c": Contact()})).strip() == "Contact"


# ---------- 3. admin Restore action ----------

def test_admin_restore_action(client, users):
    a = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    b = Contact.objects.create(email="b@x.com", sales_exec=users["bde1"])
    for c in (a, b):
        c.soft_delete(users["admin"])
    # someone re-added b's email while b was deleted: restoring b would clash
    Contact.objects.create(email="b@x.com", sales_exec=users["bde2"])
    client.force_login(users["admin"])
    r = client.post(reverse("admin:contacts_contact_changelist"),
                    {"action": "restore_contacts", "_selected_action": [a.pk, b.pk]}, follow=True)
    a.refresh_from_db(); b.refresh_from_db()
    assert a.deleted_at is None and b.deleted_at is not None
    text = " ".join(msgs(r)) if msgs(r) else r.content.decode()
    assert "1 contact restored" in r.content.decode()
    assert "b@x.com" in r.content.decode()  # the skipped one is named
    assert Contact.objects.visible_to(users["bde1"]).filter(pk=a.pk).exists()


def test_restore_action_is_admin_only(client, users):
    a = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    a.soft_delete(users["admin"])
    client.force_login(users["head"])  # Sales Head is not staff: no admin at all
    r = client.post(reverse("admin:contacts_contact_changelist"),
                    {"action": "restore_contacts", "_selected_action": [a.pk]})
    assert r.status_code == 302 and "/admin/login/" in r["Location"]
    a.refresh_from_db()
    assert a.deleted_at is not None


def test_admin_changelist_can_filter_deleted(client, users):
    a = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    a.deleted_at = timezone.now()
    Contact.objects.filter(pk=a.pk).update(deleted_at=a.deleted_at)
    client.force_login(users["admin"])
    html = client.get(reverse("admin:contacts_contact_changelist"), {"deleted_at__isnull": "False"}).content.decode()
    assert "a@x.com" in html and "Restore selected contacts" in html
