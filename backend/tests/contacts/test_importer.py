import io

import openpyxl
import pytest
from django.core.exceptions import PermissionDenied

from contacts.importer import ImportFileError, import_contacts, rejected_rows_csv
from contacts.models import Campaign, Contact, Location

HEADER = "Account Name,Company,First Name,Last Name,Email,Alt Email,Phone,Mobile,Alternate Mobile,Linkedin Url,Designation,Company Website,Location,Company Linekdin URL,Currency,Comment,Sales Exec,Sales Manager,IST,Campaign"


def csv_bytes(*rows, header=HEADER, bom=False):
    text = header + "\n" + "\n".join(rows) + "\n"
    return (b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8")


def row(email, first="Jane", mobile="9876543210", exec_="", campaign="", location="", currency="INR", linkedin=""):
    return f"Acme,Acme Ltd,{first},Doe,{email},,,{mobile},,{linkedin},CTO,acme.com,{location},,{currency},hi,{exec_},,,{campaign}"


def run(data, actor, name="c.csv", **kw):
    return import_contacts(io.BytesIO(data), name, actor, **kw)


def test_good_file_creates_all_rows(users):
    Campaign.objects.create(name="Q1")
    Location.objects.create(name="Mumbai")
    rep = run(csv_bytes(row("a@x.com", campaign="Q1", location="Mumbai", exec_="bde1"), row("b@x.com", exec_="bde2")), users["head"])
    assert rep.created == 2 and not rep.duplicates and not rep.rejected
    c = Contact.objects.get(email="a@x.com")
    assert c.sales_exec == users["bde1"] and c.sales_manager == users["head"]
    assert c.campaign.name == "Q1" and c.location.name == "Mumbai" and c.mobile == "+919876543210"


def test_duplicate_in_file_and_in_db_reported_not_created(users):
    Contact.objects.create(email="old@x.com", first_name="O")
    rep = run(csv_bytes(row("new@x.com"), row(" NEW@x.com"), row("old@x.com")), users["head"])
    assert rep.created == 1 and len(rep.duplicates) == 2 and not rep.rejected
    assert Contact.objects.filter(email="new@x.com").count() == 1


def test_soft_deleted_email_can_be_reimported(users):
    c = Contact.objects.create(email="gone@x.com")
    c.soft_delete(users["admin"])
    assert run(csv_bytes(row("gone@x.com")), users["head"]).created == 1


def test_bad_rows_rejected_others_created(users):
    rep = run(csv_bytes(row("ok@x.com"), row("bad-email"), row("p@x.com", mobile="abc"), row("", first="NoEmail"), row("u@x.com", exec_="nobody"), row("c@x.com", currency="XXX"), row("l@x.com", linkedin="https://evil.com/in/x"), row("k@x.com", campaign="Nope")), users["head"])
    assert rep.created == 1
    assert len(rep.rejected) == 7
    assert {i.row for i in rep.rejected} == {3, 4, 5, 6, 7, 8, 9}


def test_unknown_campaign_created_when_flag_set(users):
    rep = run(csv_bytes(row("k@x.com", campaign="Brand New", location="Pune")), users["head"], create_lookups=True)
    assert rep.created == 1 and Campaign.objects.filter(name="Brand New").exists() and Location.objects.filter(name="Pune").exists()


def test_bom_blank_rows_extra_columns_and_cp1252(users):
    data = csv_bytes(row("a@x.com"), ",,,,,,,,,,,,,,,,,,,", row("b@x.com"), header=HEADER + ",Junk", bom=True)
    data = data.replace(b"CTO,", b"CTO,")  # unchanged
    rep = run(data, users["head"])
    assert rep.created == 2 and not rep.rejected
    latin = csv_bytes(row("c@x.com", first="José")).decode().encode("cp1252")
    assert run(latin, users["head"]).created == 1
    assert Contact.objects.get(email="c@x.com").first_name == "José"


def test_missing_email_column_raises(users):
    with pytest.raises(ImportFileError):
        run(b"First Name,Last Name\nA,B\n", users["head"])
    with pytest.raises(ImportFileError):
        run(b"", users["head"])
    with pytest.raises(ImportFileError):
        run(b"\x00\x01garbage", users["head"], name="x.xlsx")


def test_xlsx_import_matches_csv(users):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEADER.split(","))
    ws.append(["Acme", "Acme Ltd", "Jane", "Doe", "x@x.com", None, None, 9876543210, None, None, "CTO", "acme.com", None, None, "INR", "hi", None, None, None, None])
    buf = io.BytesIO()
    wb.save(buf)
    rep = run(buf.getvalue(), users["head"], name="c.xlsx")
    assert rep.created == 1 and Contact.objects.get(email="x@x.com").mobile == "+919876543210"


def test_sde_bde_rows_always_owned_by_uploader(users):
    rep = run(csv_bytes(row("a@x.com", exec_="bde2")), users["bde1"])
    assert rep.created == 1
    assert Contact.objects.get(email="a@x.com").sales_exec == users["bde1"]
    assert rep.notes  # told that Sales Exec column was ignored


def test_bde_cannot_create_lookups(users):
    rep = run(csv_bytes(row("a@x.com", campaign="Sneaky")), users["bde1"], create_lookups=True)
    assert rep.created == 0 and len(rep.rejected) == 1 and not Campaign.objects.exists()


def test_both_spellings_of_company_linkedin_header(users):
    h = HEADER.replace("Linekdin", "Linkedin")
    data = csv_bytes(row("a@x.com").replace(",,INR", ",https://www.linkedin.com/company/acme,INR"), header=h)
    run(data, users["head"])
    assert Contact.objects.get(email="a@x.com").company_linkedin_url == "https://www.linkedin.com/company/acme"


def test_rejected_rows_csv_has_reason(users):
    rep = run(csv_bytes(row("bad-email")), users["head"])
    out = rejected_rows_csv(rep)
    assert "Reason" in out.splitlines()[0] and "bad-email" in out


def test_unattributed_user_forbidden():
    class Anon:
        role = None
    with pytest.raises(PermissionDenied):
        run(csv_bytes(row("a@x.com")), Anon())


def test_lookup_created_by_someone_else_midway_does_not_crash(users):
    """Two uploads creating the same new Campaign/Location at once must not 500 (found in a live 200k upload)."""
    from unittest.mock import patch
    Location.objects.create(name="Kolkata")
    Campaign.objects.create(name="Racey")
    with patch.object(Location.objects, "all", return_value=Location.objects.none()), \
         patch.object(Campaign.objects, "all", return_value=Campaign.objects.none()):
        rep = run(csv_bytes(row("a@x.com", campaign="Racey", location="Kolkata")), users["head"], create_lookups=True)
    assert rep.created == 1 and Location.objects.filter(name="Kolkata").count() == 1
