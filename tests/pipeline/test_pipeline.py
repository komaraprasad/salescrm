import pytest
from django.urls import reverse

from contacts.models import Contact
from pipeline.models import Deal, Stage


@pytest.fixture
def deals(users):
    a = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    b = Contact.objects.create(email="b@x.com", sales_exec=users["bde2"])
    s = Stage.objects.get(name="New")
    return (Deal.objects.create(contact=a, title="DealA", stage=s, owner=users["bde1"]),
            Deal.objects.create(contact=b, title="DealB", stage=s, owner=users["bde2"]))


def test_seeded_stages_in_order(db):
    assert list(Stage.objects.values_list("name", flat=True)) == ["New", "Qualified", "Proposal", "Negotiation", "Won", "Lost"]


def test_move_deal_sets_and_clears_closed_at(client, users, deals):
    client.force_login(users["bde1"])
    won = Stage.objects.get(name="Won")
    r = client.post(reverse("deal_move", args=[deals[0].pk]), {"stage_id": won.pk})
    assert r.status_code == 200
    deals[0].refresh_from_db()
    assert deals[0].closed_at is not None and deals[0].stage == won
    client.post(reverse("deal_move", args=[deals[0].pk]), {"stage_id": Stage.objects.get(name="New").pk})
    deals[0].refresh_from_db()
    assert deals[0].closed_at is None


def test_bde_cannot_move_other_users_deal(client, users, deals):
    client.force_login(users["bde1"])
    assert client.post(reverse("deal_move", args=[deals[1].pk]), {"stage_id": Stage.objects.first().pk}).status_code == 404


def test_kanban_shows_only_visible_deals(client, users, deals):
    client.force_login(users["bde1"])
    html = client.get(reverse("kanban")).content.decode()
    assert "DealA" in html and "DealB" not in html
    client.force_login(users["head"])
    html = client.get(reverse("kanban")).content.decode()
    assert "DealA" in html and "DealB" in html


def test_add_deal_validates_value(client, users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    client.force_login(users["bde1"])
    client.post(reverse("deal_create", args=[c.pk]), {"title": "T", "value": "abc"})
    client.post(reverse("deal_create", args=[c.pk]), {"title": "T", "value": "-5"})
    assert Deal.objects.count() == 0
    client.post(reverse("deal_create", args=[c.pk]), {"title": "T", "value": "1500.50"})
    assert Deal.objects.get().value == 1500.50
