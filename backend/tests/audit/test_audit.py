import pytest
from django.urls import get_resolver

from audit.middleware import set_current_user
from audit.models import AuditLog
from contacts.models import Contact


@pytest.fixture(autouse=True)
def clear_user():
    yield
    set_current_user(None)


def test_contact_update_logs_old_and_new_value(users):
    set_current_user(users["bde1"])
    c = Contact.objects.create(email="a@x.com", first_name="Old", sales_exec=users["bde1"])
    assert AuditLog.objects.filter(action="create", object_id=str(c.pk), actor=users["bde1"]).exists()
    c.first_name = "New"
    c.save()
    log = AuditLog.objects.filter(action="update", object_id=str(c.pk)).latest("id")
    assert log.changes["first_name"] == ["Old", "New"]


def test_soft_delete_logged(users):
    c = Contact.objects.create(email="a@x.com")
    set_current_user(users["admin"])
    c.soft_delete(users["admin"])
    assert AuditLog.objects.filter(action="delete", object_id=str(c.pk)).exists()


def test_import_logs_one_summary_row(users):
    import io
    from contacts.importer import import_contacts

    data = b"Email,First Name\na@x.com,A\nb@x.com,B\n"
    import_contacts(io.BytesIO(data), "x.csv", users["head"])
    logs = AuditLog.objects.filter(action="import")
    assert logs.count() == 1 and logs[0].changes["created"] == 2
    assert not AuditLog.objects.filter(action="create").exists()  # bulk rows are summarised


def test_audit_log_has_no_edit_or_delete_urls():
    names = {p.name for p in get_resolver().url_patterns if getattr(p, "name", None)}
    assert not any("audit" in n and ("edit" in n or "delete" in n) for n in names)
