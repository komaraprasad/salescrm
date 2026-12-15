import io

import pytest
from django.urls import reverse

from audit.models import AuditLog
from contacts.models import Campaign, Contact

HDR = "Email,First Name,Last Name,Campaign\n"


def login(client, user):
    client.force_login(user)
    return client


@pytest.fixture
def two(users):
    a = Contact.objects.create(email="a@x.com", first_name="Alpha", company="Acme", sales_exec=users["bde1"])
    b = Contact.objects.create(email="b@x.com", first_name="Beta", company="Zeta", sales_exec=users["bde2"])
    return a, b


def test_login_required_redirects(client):
    r = client.get(reverse("contact_list"))
    assert r.status_code == 302 and "/login/" in r["Location"]


def test_bde_gets_404_for_other_users_contact(client, users, two):
    a, b = two
    login(client, users["bde1"])
    assert client.get(reverse("contact_detail", args=[a.pk])).status_code == 200
    for name in ("contact_detail", "contact_edit"):
        assert client.get(reverse(name, args=[b.pk])).status_code == 404
    assert client.post(reverse("contact_edit", args=[b.pk]), {"email": "hack@x.com"}).status_code == 404


def test_list_shows_only_own_and_search_works(client, users, two):
    login(client, users["bde1"])
    html = client.get(reverse("contact_list")).content.decode()
    assert "a@x.com" in html and "b@x.com" not in html
    login(client, users["head"])
    assert "Zeta" in client.get(reverse("contact_list"), {"q": "zeta"}).content.decode()
    assert "a@x.com" not in client.get(reverse("contact_list"), {"q": "zeta"}).content.decode()


def test_export_view_403_for_bde_ok_for_head(client, users, two):
    login(client, users["bde1"])
    assert client.get(reverse("contact_export")).status_code == 403
    login(client, users["head"])
    r = client.get(reverse("contact_export"))
    assert r.status_code == 200 and b"a@x.com" in b"".join(r.streaming_content)


def test_delete_only_admin(client, users, two):
    a, _ = two
    for who in ("bde1", "head"):
        login(client, users[who])
        assert client.post(reverse("contact_delete", args=[a.pk])).status_code in (403, 404)
    assert Contact.objects.visible_to(users["admin"]).count() == 2
    login(client, users["admin"])
    client.post(reverse("contact_delete", args=[a.pk]))
    assert Contact.objects.visible_to(users["admin"]).count() == 1


def test_import_page_report_and_rejected_download(client, users, tmp_path, settings):
    settings.BASE_DIR = tmp_path
    import contacts.views as v
    v.REPORT_DIR = tmp_path / "reports"
    login(client, users["head"])
    f = io.BytesIO((HDR + "ok@x.com,A,B,\nbad,C,D,\n").encode())
    f.name = "c.csv"
    r = client.post(reverse("contact_import"), {"file": f})
    html = r.content.decode()
    assert r.status_code == 200 and "contact added" in html and "Invalid email" in html  # 1 contact added (singular)
    dl = client.get(reverse("import_report"))
    assert dl.status_code == 200 and b"Reason" in b"".join(dl.streaming_content)
    assert Contact.objects.filter(email="ok@x.com").exists()


def test_import_bad_file_shows_message_not_500(client, users):
    login(client, users["head"])
    f = io.BytesIO(b"Name\nA\n")
    f.name = "c.csv"
    r = client.post(reverse("contact_import"), {"file": f})
    assert r.status_code == 200 and "has no" in r.content.decode() and "Download the template" in r.content.decode()
    assert client.post(reverse("contact_import"), {}).status_code == 200


def test_bde_import_assigned_to_self(client, users):
    login(client, users["bde1"])
    f = io.BytesIO((HDR + "mine@x.com,A,B,\n").encode())
    f.name = "c.csv"
    client.post(reverse("contact_import"), {"file": f})
    assert Contact.objects.get(email="mine@x.com").sales_exec == users["bde1"]


def test_create_contact_form_and_duplicate_message(client, users, two):
    login(client, users["bde2"])
    r = client.post(reverse("contact_create"), {"email": "a@x.com", "first_name": "X"})
    assert r.status_code == 200 and "already exists" in r.content.decode()
    r = client.post(reverse("contact_create"), {"email": "NEW@x.com", "first_name": "N", "mobile": "98765 43210"})
    assert r.status_code == 302
    c = Contact.objects.get(email="new@x.com")
    assert c.sales_exec == users["bde2"] and c.mobile == "+919876543210"


def test_bulk_assign_and_audit(client, users, two):
    login(client, users["head"])
    ids = list(Contact.objects.values_list("pk", flat=True))
    client.post(reverse("bulk_action"), {"action": "assign", "scope": "ids", "ids": ids, "owner": users["sde"].pk})
    assert Contact.objects.filter(sales_exec=users["sde"]).count() == 2
    assert AuditLog.objects.filter(action="update", changes__bulk_assign=2).exists()
    login(client, users["bde1"])
    assert client.post(reverse("bulk_action"), {"action": "assign", "ids": ids, "owner": users["bde1"].pk}).status_code == 403


def test_bulk_delete_admin_only(client, users, two):
    ids = list(Contact.objects.values_list("pk", flat=True))
    login(client, users["head"])
    assert client.post(reverse("bulk_action"), {"action": "delete", "ids": ids}).status_code == 403
    login(client, users["admin"])
    client.post(reverse("bulk_action"), {"action": "delete", "scope": "ids", "ids": ids})
    assert Contact.objects.visible_to(users["admin"]).count() == 0
