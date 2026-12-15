"""Extra contact-list filters: designation, company, created from/to (IST), no activity."""
import csv
import io
from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity
from contacts.models import Contact


def ist(d, t=time(12, 0)):
    return timezone.make_aware(datetime.combine(d, t))


@pytest.fixture
def rows(users):
    today = timezone.localdate()
    mk = lambda email, exec_, **kw: Contact.objects.create(email=email, sales_exec=users[exec_], **kw)
    c = dict(
        a=mk("a@x.com", "bde1", designation="CTO", company="Acme Retail"),
        b=mk("b@x.com", "bde1", designation="CEO", company="Zenith Foods"),
        c=mk("c@x.com", "bde2", designation="CTO", company="Acme Retail"),
        d=mk("d@x.com", "bde2", designation="Head of Sales", company="Nova Pharma"),
    )
    Contact.objects.filter(pk=c["a"].pk).update(ist=ist(today - timedelta(days=10)))
    Contact.objects.filter(pk=c["c"].pk).update(ist=ist(today - timedelta(days=10)))
    # IST day boundaries: b at 00:00 today, d at 23:59 yesterday
    Contact.objects.filter(pk=c["b"].pk).update(ist=ist(today, time(0, 0)))
    Contact.objects.filter(pk=c["d"].pk).update(ist=ist(today - timedelta(days=1), time(23, 59)))
    Activity.objects.create(contact=c["b"], body="called", created_by=users["bde1"])
    Activity.objects.create(contact=c["c"], body="note", created_by=users["bde2"])
    return c


def listed(client, user, **params):
    client.force_login(user)
    r = client.get(reverse("contact_list"), params)
    assert r.status_code == 200
    return sorted(x.email for x in r.context["page"].object_list), r


@pytest.mark.parametrize("params, expected", [
    ({"designation": "cto"}, ["a@x.com", "c@x.com"]),
    ({"company": "acme"}, ["a@x.com", "c@x.com"]),
    ({"no_activity": "1"}, ["a@x.com", "d@x.com"]),
    ({"designation": "cto", "company": "acme", "no_activity": "1"}, ["a@x.com"]),
    ({"designation": "cto", "q": "c@x"}, ["c@x.com"]),  # combines with the existing search
])
def test_text_and_activity_filters(client, users, rows, params, expected):
    assert listed(client, users["head"], **params)[0] == expected


def test_created_from_and_to_are_ist_days(client, users, rows):
    today = timezone.localdate()
    y = (today - timedelta(days=1)).isoformat()
    assert listed(client, users["head"], created_from=today.isoformat())[0] == ["b@x.com"]
    assert listed(client, users["head"], created_to=y)[0] == ["a@x.com", "c@x.com", "d@x.com"]  # to-date is inclusive
    assert listed(client, users["head"], created_from=y, created_to=y)[0] == ["d@x.com"]
    assert len(listed(client, users["head"], created_from="not-a-date")[0]) == 4  # invalid dates are ignored


@pytest.mark.parametrize("params", [
    {"designation": "cto"}, {"company": "acme"}, {"no_activity": "1"},
    {"created_from": "2000-01-01"}, {"created_to": "2999-01-01"},
    {"designation": "cto", "company": "acme", "created_from": "2000-01-01", "no_activity": "1"},
])
def test_bde_never_sees_others_through_filters(client, users, rows, params):
    emails, _ = listed(client, users["bde1"], **params)
    own = set(Contact.objects.filter(sales_exec=users["bde1"]).values_list("email", flat=True))
    assert emails and set(emails) <= own


def test_pagination_keeps_filters(client, users):
    for i in range(60):
        Contact.objects.create(email=f"cto{i}@x.com", designation="CTO", sales_exec=users["bde1"])
    for i in range(5):
        Contact.objects.create(email=f"ceo{i}@x.com", designation="CEO", sales_exec=users["bde1"])
    _, r = listed(client, users["head"], designation="cto", no_activity="1")
    html = r.content.decode()
    assert r.context["page"].paginator.count == 60
    assert "designation=cto" in html and "no_activity=1" in html and "page=2" in html
    r2 = client.get(reverse("contact_list"), {"designation": "cto", "no_activity": "1", "page": 2})
    assert r2.context["page"].paginator.count == 60 and len(r2.context["page"].object_list) == 10


def test_export_honours_filters(client, users, rows):
    client.force_login(users["head"])
    r = client.get(reverse("contact_export"), {"designation": "cto", "no_activity": "1"})
    data = list(csv.reader(io.StringIO(b"".join(r.streaming_content).decode())))
    assert sorted(row[4] for row in data[1:]) == ["a@x.com"]


def test_bulk_assign_all_matching_honours_filters(client, users, rows):
    client.force_login(users["head"])
    client.post(reverse("bulk_action") + "?company=acme&designation=cto",
                {"action": "assign", "scope": "all", "owner": users["sde"].pk})
    moved = sorted(Contact.objects.filter(sales_exec=users["sde"]).values_list("email", flat=True))
    assert moved == ["a@x.com", "c@x.com"]


def test_filter_inputs_and_clear_link_render(client, users, rows):
    _, r = listed(client, users["head"], designation="cto")
    html = r.content.decode()
    for name in ('name="designation"', 'name="company"', 'name="created_from"', 'name="created_to"', 'name="no_activity"'):
        assert name in html
    assert 'value="cto"' in html and ">Clear</a>" in html
