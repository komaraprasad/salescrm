"""Pipeline board: at most 50 cards per column, header count and total still cover every deal."""
from decimal import Decimal

from django.urls import reverse

from contacts.models import Contact
from pipeline.models import Deal, Stage


def test_column_capped_at_50_with_true_totals(client, users):
    new, won = Stage.objects.get(name="New"), Stage.objects.get(name="Won")
    contact = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    deals = [Deal.objects.create(contact=contact, title=f"D{i}", value=Decimal(10), stage=new, owner=users["bde1"]) for i in range(55)]
    Deal.objects.create(contact=contact, title="W", value=Decimal(7), stage=won, owner=users["bde1"])
    client.force_login(users["head"])
    r = client.get(reverse("kanban"))
    cols = {c["stage"].name: c for c in r.context["columns"]}
    assert len(cols["New"]["deals"]) == 50
    assert cols["New"]["count"] == 55 and cols["New"]["total"] == Decimal(550)
    assert [d.pk for d in cols["New"]["deals"]][:1] == [deals[-1].pk]  # newest first
    assert cols["Won"]["count"] == 1 and cols["Won"]["total"] == Decimal(7) and len(cols["Won"]["deals"]) == 1
    html = r.content.decode()
    assert "Showing 50 of 55" in html and html.count("Showing 50 of") == 1
    assert html.count('class="deal" draggable="true"') == 51  # cards stay draggable


def test_cap_respects_role_scoping_and_owner_filter(client, users):
    new = Stage.objects.get(name="New")
    mine = Contact.objects.create(email="m@x.com", sales_exec=users["bde1"])
    theirs = Contact.objects.create(email="t@x.com", sales_exec=users["bde2"])
    for i in range(3):
        Deal.objects.create(contact=mine, title=f"M{i}", value=1, stage=new)
        Deal.objects.create(contact=theirs, title=f"T{i}", value=1, stage=new)
    client.force_login(users["bde1"])
    col = client.get(reverse("kanban")).context["columns"][0]
    assert col["count"] == 3 and {d.title for d in col["deals"]} == {"M0", "M1", "M2"}
    client.force_login(users["head"])
    col = client.get(reverse("kanban"), {"owner": users["bde2"].pk}).context["columns"][0]
    assert col["count"] == 3 and {d.title for d in col["deals"]} == {"T0", "T1", "T2"}


def test_move_still_works_for_capped_board(client, users):
    new, qual = Stage.objects.get(name="New"), Stage.objects.get(name="Qualified")
    contact = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    d = Deal.objects.create(contact=contact, title="D", value=1, stage=new)
    client.force_login(users["bde1"])
    assert client.post(reverse("deal_move", args=[d.pk]), {"stage_id": qual.pk}).status_code == 200
    d.refresh_from_db()
    assert d.stage == qual
