"""200,000-contact scale test. Run on PostgreSQL:  DATABASE_URL=postgres://... pytest -m perf -s"""
import sys
import time
from pathlib import Path

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from make_fake_contacts import generate  # noqa: E402

from contacts.importer import import_contacts  # noqa: E402
from contacts.models import Campaign, Contact, Location  # noqa: E402

pytestmark = pytest.mark.perf
N = 200_000


def test_import_and_query_200k(users, tmp_path, client):
    path = tmp_path / "fake.csv"
    generate(path, N)
    t0 = time.time()
    with open(path, "rb") as fh:
        rep = import_contacts(fh, "fake.csv", users["head"], create_lookups=True)
    import_s = time.time() - t0
    print(f"\nDB vendor: {connection.vendor}")
    print(f"IMPORT {N:,} rows: {import_s:.1f}s  created={rep.created:,} duplicates={len(rep.duplicates):,} rejected={len(rep.rejected):,}")
    assert rep.total_rows == N
    assert rep.created + len(rep.duplicates) + len(rep.rejected) == N
    assert Contact.objects.count() == rep.created
    assert len(rep.rejected) > 0 and len(rep.duplicates) > 0

    # Re-uploading the same file must create nothing new.
    with open(path, "rb") as fh:
        again = import_contacts(fh, "fake.csv", users["head"])
    print(f"RE-IMPORT: created={again.created} duplicates={len(again.duplicates):,}")
    assert again.created == 0

    sample = Contact.objects.order_by("pk")[1000]
    t = time.time()
    hit = Contact.objects.visible_to(users["head"]).filter(email=sample.email)
    assert hit.count() == 1
    email_ms = (time.time() - t) * 1000
    t = time.time()
    list(Contact.objects.visible_to(users["head"])[:50])
    list_ms = (time.time() - t) * 1000
    client.force_login(users["head"])
    t = time.time()
    r = client.get("/", {"q": "company42"})
    search_ms = (time.time() - t) * 1000
    assert r.status_code == 200
    t = time.time()
    r = client.get("/")
    page_ms = (time.time() - t) * 1000
    assert r.status_code == 200
    print(f"exact email lookup {email_ms:.0f}ms | first 50 rows {list_ms:.0f}ms | list page (no filter) {page_ms:.0f}ms | text search page {search_ms:.0f}ms")

    # Role scoping at scale: a BDE sees only their own third of the data, never anyone else's.
    bde = users["bde1"]
    mine = Contact.objects.visible_to(bde).count()
    total = Contact.objects.visible_to(users["head"]).count()
    print(f"bde1 sees {mine:,} of {total:,}")
    assert 0 < mine < total
    assert not Contact.objects.visible_to(bde).exclude(sales_exec=bde).exists()
    client.force_login(bde)
    assert client.get("/", {"q": "company42"}).status_code == 200

    assert email_ms < 200 and page_ms < 2000
