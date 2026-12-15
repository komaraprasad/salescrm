import csv
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from contacts.exporter import export_contacts_csv
from contacts.importer import import_contacts, rejected_rows_csv, ImportReport, RowIssue
from contacts.models import Contact
from pipeline.models import Deal, Stage


# FIX 1
def test_bulk_action_rejects_external_next(client, users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    client.force_login(users["head"])
    r = client.post(reverse("bulk_action"), {"action": "assign", "ids": [c.pk], "owner": users["bde2"].pk,
                                              "next": "https://evil.example/"})
    assert r.status_code == 302
    assert "evil.example" not in r["Location"]
    assert r["Location"] == reverse("contact_list")


def test_bulk_action_keeps_local_next(client, users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    client.force_login(users["head"])
    r = client.post(reverse("bulk_action"), {"action": "assign", "ids": [c.pk], "owner": users["bde2"].pk,
                                              "next": "/?q=a"})
    assert r["Location"] == "/?q=a"


# FIX 2
def test_deal_follows_contact_after_bulk_assign(client, users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    s = Stage.objects.get(name="New")
    d = Deal.objects.create(contact=c, title="DealA", stage=s, owner=users["bde1"])
    client.force_login(users["head"])
    client.post(reverse("bulk_action"), {"action": "assign", "ids": [c.pk], "owner": users["bde2"].pk})

    assert not Deal.objects.visible_to(users["bde1"]).filter(pk=d.pk).exists()
    assert Deal.objects.visible_to(users["bde2"]).filter(pk=d.pk).exists()

    client.force_login(users["bde1"])
    assert "DealA" not in client.get(reverse("kanban")).content.decode()
    assert client.post(reverse("deal_move", args=[d.pk]), {"stage_id": s.pk}).status_code == 404

    client.force_login(users["bde2"])
    html = client.get(reverse("kanban")).content.decode()
    assert "DealA" in html and "bde2" in html
    assert client.post(reverse("deal_move", args=[d.pk]), {"stage_id": s.pk}).status_code == 200

    client.force_login(users["head"])
    html = client.get(reverse("kanban"), {"owner": users["bde2"].pk}).content.decode()
    assert "DealA" in html
    html = client.get(reverse("kanban"), {"owner": users["bde1"].pk}).content.decode()
    assert "DealA" not in html


# FIX 3
def test_export_import_round_trip_phones(users):
    Contact.objects.create(email="a@x.com", mobile="9876543210", phone="+1 650 253 0000", sales_exec=users["bde1"])
    Contact.objects.create(email="b@x.com", mobile="+44 20 7946 0958", sales_exec=users["bde1"])
    before = {c.email: (c.mobile, c.phone) for c in Contact.objects.all()}
    text = "".join(export_contacts_csv(Contact.objects.all(), users["admin"]))
    assert "'+" not in text
    Contact.objects.all().delete()
    report = import_contacts(SimpleUploadedFile("x.csv", text.encode()), "x.csv", users["admin"])
    assert report.rejected == [] and report.duplicates == []
    assert {c.email: (c.mobile, c.phone) for c in Contact.objects.all()} == before


def test_export_still_escapes_formulas(users):
    Contact.objects.create(email="a@x.com", comment="=1+1", designation="-x", company="\tx", account_name="+notphone")
    text = "".join(export_contacts_csv(Contact.objects.all(), users["admin"]))
    assert "'=1+1" in text and "'-x" in text and "'\tx" in text and "'+notphone" in text


def test_import_strips_leading_apostrophe(users):
    data = "Email,Mobile,Company\n'a@x.com,'+919876543210,'Acme\n"
    report = import_contacts(SimpleUploadedFile("x.csv", data.encode()), "x.csv", users["admin"])
    assert report.created == 1
    c = Contact.objects.get()
    assert (c.email, c.mobile, c.company) == ("a@x.com", "+919876543210", "Acme")


def test_rejected_csv_escapes_tab_and_cr(users):
    r = ImportReport(rejected=[RowIssue(2, "", "bad", {"Company": "\tx", "Comment": "\ry"})])
    rows = list(csv.reader(io.StringIO(rejected_rows_csv(r), newline="")))
    assert rows[1][1] == "'\tx" and rows[1][15] == "'\ry"
