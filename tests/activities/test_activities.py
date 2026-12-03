from django.urls import reverse

from activities.models import Activity
from contacts.models import Contact


def test_add_note_appears_on_contact_detail(client, users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    client.force_login(users["bde1"])
    client.post(reverse("activity_add", args=[c.pk]), {"kind": "note", "body": "Called, wants pricing"})
    assert "wants pricing" in client.get(reverse("contact_detail", args=[c.pk])).content.decode()


def test_bde_cannot_add_activity_to_other_users_contact(client, users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde2"])
    client.force_login(users["bde1"])
    assert client.post(reverse("activity_add", args=[c.pk]), {"kind": "note", "body": "x"}).status_code == 404
    assert not Activity.objects.exists()


def test_task_toggle_and_bad_input(client, users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    client.force_login(users["bde1"])
    client.post(reverse("activity_add", args=[c.pk]), {"kind": "task", "body": "Follow up", "due_at": "2026-12-10T10:00"})
    client.post(reverse("activity_add", args=[c.pk]), {"kind": "task", "body": "bad", "due_at": "garbage"})
    client.post(reverse("activity_add", args=[c.pk]), {"kind": "hack", "body": "x"})
    t = Activity.objects.get()
    client.post(reverse("task_toggle", args=[t.pk]))
    t.refresh_from_db()
    assert t.done
