"""Over-long upload cells, chunked export and friendly messages for bad form input."""
import csv
import io

import pytest
from django.conf import settings

from activities.models import Activity
from contacts import exporter
from contacts.importer import import_contacts
from contacts.models import Campaign, Contact, Location
from pipeline.models import Deal


def upload(text, actor, **kw):
    return import_contacts(io.BytesIO(text.encode()), "x.csv", actor, **kw)


@pytest.mark.parametrize("label,limit", [
    ("Account Name", 255), ("Company", 255), ("First Name", 120), ("Last Name", 120), ("Designation", 200)])
def test_too_long_cell_rejects_only_that_row(users, label, limit):
    rep = upload(f"Email,{label}\na@example.com,{'x' * (limit + 1)}\nb@example.com,{'x' * limit}\n", users["admin"])
    assert (rep.created, len(rep.rejected)) == (1, 1)
    assert rep.rejected[0].reason == f"{label} is too long ({limit + 1} characters, the limit is {limit})"
    assert Contact.objects.get().email == "b@example.com"


@pytest.mark.parametrize("label,value", [
    ("Linkedin Url", "linkedin.com/in/" + "x" * 300), ("Company Linkedin URL", "linkedin.com/company/" + "x" * 300),
    ("Company Website", "example.com/" + "x" * 300)])
def test_too_long_url_rejected(users, label, value):
    rep = upload(f"Email,{label}\na@example.com,{value}\n", users["admin"])
    assert rep.created == 0 and rep.rejected[0].reason.startswith(f"{label} is too long")


@pytest.mark.parametrize("label,model", [("Campaign", Campaign), ("Location", Location)])
def test_too_long_lookup_name_is_not_created(users, label, model):
    rep = upload(f"Email,{label}\na@example.com,{'x' * 121}\n", users["admin"], create_lookups=True)
    assert len(rep.rejected) == 1 and "too long" in rep.rejected[0].reason
    assert not model.objects.exists()


def test_update_mode_rejects_too_long_and_keeps_contact(users):
    Contact.objects.create(email="a@example.com", first_name="Asha")
    rep = upload(f"Email,First Name\na@example.com,{'x' * 121}\n", users["admin"], update_existing=True)
    assert len(rep.rejected) == 1
    assert Contact.objects.get().first_name == "Asha"


def test_long_comment_allowed_and_nul_characters_removed(users):
    rep = upload("Email,Comment,First Name\na@example.com," + "c" * 5000 + ",As\x00ha\n", users["admin"])
    assert rep.created == 1
    c = Contact.objects.get()
    assert c.first_name == "Asha" and len(c.comment) == 5000


def test_export_reads_in_chunks_without_missing_or_repeating_rows(users, monkeypatch):
    monkeypatch.setattr(exporter, "CHUNK", 3)
    for i in range(10):
        Contact.objects.create(email=f"u{i}@example.com")
    rows = list(csv.DictReader(io.StringIO("".join(exporter.export_contacts_csv(Contact.objects.all(), users["admin"])))))
    assert [r["Email"] for r in rows] == [f"u{i}@example.com" for i in range(9, -1, -1)]


def test_no_server_side_cursors_for_the_pooled_database():
    assert settings.DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] is True


@pytest.mark.parametrize("owner", ["", "abc", None])
def test_assign_without_a_person_shows_message(client, users, owner):
    c = Contact.objects.create(email="a@example.com", sales_exec=users["bde1"])
    client.force_login(users["admin"])
    data = {"action": "assign", "ids": [c.pk]} | ({} if owner is None else {"owner": owner})
    r = client.post("/contacts/bulk/", data, follow=True)
    assert r.status_code == 200 and b"Choose a person to assign to" in r.content
    c.refresh_from_db()
    assert c.sales_exec == users["bde1"]


@pytest.mark.parametrize("value", ["NaN", "Infinity", "abc", "-1", "9999999999999"])
def test_bad_deal_value_shows_message(client, users, value):
    c = Contact.objects.create(email="a@example.com", sales_exec=users["bde1"])
    client.force_login(users["bde1"])
    r = client.post(f"/contacts/{c.pk}/deals/add/", {"value": value}, follow=True)
    assert r.status_code == 200 and b"Deal value" in r.content
    assert not Deal.objects.exists()


def test_bad_stage_and_due_date(client, users):
    c = Contact.objects.create(email="a@example.com", sales_exec=users["bde1"])
    client.force_login(users["bde1"])
    assert client.post(f"/contacts/{c.pk}/deals/add/", {"value": "5", "stage_id": "x"}).status_code == 302
    d = Deal.objects.get()
    assert client.post(f"/pipeline/deals/{d.pk}/move/", {"stage_id": "x"}).status_code == 404
    r = client.post(f"/contacts/{c.pk}/activities/add/",
                    {"kind": "task", "body": "x", "due_at": "2026-13-45T10:00"}, follow=True)
    assert b"due date is not valid" in r.content
    assert not Activity.objects.exists()
