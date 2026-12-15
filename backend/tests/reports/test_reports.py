from datetime import timedelta

import pytest
from django.utils import timezone

from activities.models import Activity
from contacts.models import Campaign, Contact
from pipeline.models import Deal, Stage
from reports import queries


def test_win_loss_counts(users):
    c = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    for stage in ("Won", "Won", "Lost", "New"):
        Deal.objects.create(contact=c, title="d", stage=Stage.objects.get(name=stage), owner=users["bde1"])
    assert queries.win_loss(users["head"]) == {"won": 2, "lost": 1, "open": 1}


def test_leads_per_campaign_respects_role(users):
    camp = Campaign.objects.create(name="Q1")
    Contact.objects.create(email="a@x.com", sales_exec=users["bde1"], campaign=camp)
    Contact.objects.create(email="b@x.com", sales_exec=users["bde2"], campaign=camp)
    assert queries.leads_per_campaign(users["bde1"]) == [("Q1", 1)]
    assert queries.leads_per_campaign(users["head"]) == [("Q1", 2)]


def test_unattended_excludes_recent_and_contacted(users):
    old = timezone.now() - timedelta(days=10)
    a = Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    b = Contact.objects.create(email="b@x.com", sales_exec=users["bde1"])
    Contact.objects.create(email="c@x.com", sales_exec=users["bde1"])  # too new
    Contact.objects.filter(pk__in=[a.pk, b.pk]).update(ist=old)
    Activity.objects.create(contact=b, body="called", created_by=users["bde1"])
    assert [c.email for c in queries.unattended_leads(users["head"])] == ["a@x.com"]


def test_leads_per_exec_sales_head_sees_all(users):
    Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    Contact.objects.create(email="b@x.com")
    assert dict(queries.leads_per_exec(users["head"])) == {"bde1": 1, "(unassigned)": 1}


def test_dashboard_renders_for_each_role(client, users):
    from django.urls import reverse
    Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    for who in users:
        client.force_login(users[who])
        assert client.get(reverse("reports")).status_code == 200
