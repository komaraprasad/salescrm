import io

from django.urls import reverse

from contacts.importer import import_contacts
from contacts.models import Contact, Location

HEADER = "Email,First Name,Company,Mobile,Designation,Currency,Location,Sales Exec,Sales Manager,IST"


def data(*rows):
    return (HEADER + "\n" + "\n".join(rows) + "\n").encode()


def run(raw, actor, **kw):
    return import_contacts(io.BytesIO(raw), "u.csv", actor, **kw)


def make(users, **kw):
    base = dict(email="a@x.com", first_name="Old", company="OldCo", mobile="9876543210",
                designation="CTO", currency="INR", sales_exec=users["bde1"])
    base.update(kw)
    return Contact.objects.create(**base)


def test_update_fills_non_blank_cells(users):
    c = make(users)
    rep = run(data("A@X.com,New,NewCo,9123456780,CEO,USD,,bde2,,"), users["head"], update_existing=True)
    assert (rep.created, rep.updated, rep.unchanged, rep.duplicates, rep.rejected) == (0, 1, 0, [], [])
    c.refresh_from_db()
    assert (c.first_name, c.company, c.mobile, c.designation, c.currency) == ("New", "NewCo", "+919123456780", "CEO", "USD")
    assert c.email == "a@x.com"
    assert c.sales_exec == users["bde2"] and c.sales_manager == users["head"]


def test_blank_cells_keep_old_values(users):
    c = make(users)
    rep = run(data("a@x.com,,,,Founder,,,,,"), users["head"], update_existing=True)
    assert rep.updated == 1
    c.refresh_from_db()
    assert (c.first_name, c.company, c.mobile, c.designation, c.currency, c.sales_exec) == (
        "Old", "OldCo", "+919876543210", "Founder", "INR", users["bde1"])


def test_sales_manager_and_ist_never_taken_from_file(users):
    c = make(users)
    ist = c.ist
    run(data("a@x.com,New,,,,,,,admin,2020-01-01 00:00:00"), users["head"], update_existing=True)
    c.refresh_from_db()
    assert c.sales_manager == users["head"] and c.ist == ist


def test_bde_cannot_update_other_users_contact(users):
    c = make(users, sales_exec=users["bde2"])
    rep = run(data("a@x.com,Hacked,,,,,,,,"), users["bde1"], update_existing=True)
    assert rep.updated == 0 and rep.unchanged == 0
    assert [d.reason for d in rep.duplicates] == ["Belongs to another user"]
    c.refresh_from_db()
    assert c.first_name == "Old"


def test_bde_updates_own_contact_but_not_sales_exec(users):
    c = make(users)
    rep = run(data("a@x.com,Mine,,,,,,bde2,,"), users["bde1"], update_existing=True)
    assert rep.updated == 1
    c.refresh_from_db()
    assert c.first_name == "Mine" and c.sales_exec == users["bde1"]


def test_unchanged_counted(users):
    make(users)
    rep = run(data("a@x.com,Old,OldCo,+919876543210,CTO,INR,,bde1,,", "a@x.com,X,,,,,,,,"), users["head"], update_existing=True)
    assert (rep.updated, rep.unchanged) == (0, 1)
    assert [d.reason for d in rep.duplicates] == ["Repeated inside this file"]
    assert Contact.objects.get().first_name == "Old"


def test_invalid_cell_rejected_contact_untouched(users):
    c = make(users)
    rep = run(data("a@x.com,New,,abc,,,,,,", "a@x.com,New,,,,,Atlantis,,,"), users["head"], update_existing=True)
    assert rep.updated == 0 and len(rep.rejected) == 2
    c.refresh_from_db()
    assert c.first_name == "Old" and c.location is None and not Location.objects.exists()


def test_update_can_create_lookup_when_allowed(users):
    c = make(users)
    rep = run(data("a@x.com,,,,,,Pune,,,"), users["head"], update_existing=True, create_lookups=True)
    assert rep.updated == 1
    c.refresh_from_db()
    assert c.location.name == "Pune"


def test_default_mode_still_skips(users):
    c = make(users)
    rep = run(data("a@x.com,New,,,,,,,,"), users["head"])
    assert (rep.created, rep.updated, rep.unchanged) == (0, 0, 0)
    assert [d.reason for d in rep.duplicates] == ["Already in the CRM"]
    c.refresh_from_db()
    assert c.first_name == "Old"


def test_soft_deleted_email_creates_new_contact(users):
    c = make(users)
    c.soft_delete(users["admin"])
    rep = run(data("a@x.com,Fresh,,,,,,,,"), users["head"], update_existing=True)
    assert (rep.created, rep.updated) == (1, 0)
    c.refresh_from_db()
    assert c.first_name == "Old" and c.deleted_at is not None
    assert Contact.objects.filter(email="a@x.com", deleted_at__isnull=True).get().first_name == "Fresh"


def test_upload_page_checkbox_and_counts(client, users):
    make(users)
    client.force_login(users["head"])
    assert "update_existing" in client.get(reverse("contact_import")).content.decode()
    f = io.BytesIO(data("a@x.com,New,,,,,,,,", "b@x.com,B,,,,,,,,"))
    f.name = "u.csv"
    r = client.post(reverse("contact_import"), {"file": f, "update_existing": "on"})
    rep = r.context["report"]
    assert (rep.created, rep.updated, rep.unchanged) == (1, 1, 0)
    html = r.content.decode()
    assert "updated" in html and "unchanged" in html
    assert Contact.objects.get(email="a@x.com").first_name == "New"
