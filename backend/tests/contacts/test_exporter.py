import csv
import io

import pytest
from django.core.exceptions import PermissionDenied

from contacts.exporter import export_contacts_csv
from contacts.importer import FIELD_LABELS
from contacts.models import Contact


def test_head_can_export_header_has_20_columns(users):
    Contact.objects.create(email="a@x.com", sales_exec=users["bde1"])
    text = "".join(export_contacts_csv(Contact.objects.visible_to(users["head"]), users["head"]))
    rows = list(csv.reader(io.StringIO(text)))
    assert len(rows[0]) == 20 and rows[0] == FIELD_LABELS
    assert rows[1][4] == "a@x.com" and rows[1][16] == "bde1"


@pytest.mark.parametrize("who", ["bde1", "sde"])
def test_bde_sde_export_denied(users, who):
    with pytest.raises(PermissionDenied):
        list(export_contacts_csv(Contact.objects.none(), users[who]))


def test_formula_cells_escaped(users):
    Contact.objects.create(email="a@x.com", comment='=HYPERLINK("http://evil")', designation="+1", company="@x")
    text = "".join(export_contacts_csv(Contact.objects.all(), users["admin"]))
    assert "'=HYPERLINK" in text and "'+1" in text and "'@x" in text
