import csv
import io
import re
from collections.abc import Iterator

from django.core.exceptions import PermissionDenied

from accounts.roles import can_export

from .importer import FIELD_LABELS

CHUNK = 2000  # contacts read from the database at a time


def _safe(v) -> str:
    v = "" if v is None else str(v)
    if re.fullmatch(r"\+\d{7,15}", v):  # an E.164 phone number, not a formula
        return v
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _in_chunks(qs):
    """Newest first, CHUNK rows per query. Unlike .iterator(), this needs no database cursor that stays open between
    queries (a pooled connection such as Neon's can lose it), and it never holds the whole table in memory."""
    qs, last = qs.order_by("-pk"), None
    while True:
        chunk = list((qs if last is None else qs.filter(pk__lt=last))[:CHUNK])
        yield from chunk
        if len(chunk) < CHUNK:
            return
        last = chunk[-1].pk


def export_contacts_csv(qs, actor) -> Iterator[str]:
    """Stream CSV lines in the same 20-column layout the importer reads."""
    if not can_export(actor):
        raise PermissionDenied("You are not allowed to export contacts.")
    buf = io.StringIO()
    w = csv.writer(buf)

    def flush():
        data = buf.getvalue()
        buf.seek(0)
        buf.truncate(0)
        return data

    w.writerow(FIELD_LABELS)
    yield flush()
    qs = qs.select_related("sales_exec", "sales_manager", "campaign", "location")
    for c in _in_chunks(qs):
        from django.utils import timezone

        w.writerow([_safe(v) for v in (
            c.account_name, c.company, c.first_name, c.last_name, c.email, c.alt_email, c.phone, c.mobile,
            c.alternate_mobile, c.linkedin_url, c.designation, c.company_website,
            c.location.name if c.location else "", c.company_linkedin_url, c.currency, c.comment,
            c.sales_exec.username if c.sales_exec else "", c.sales_manager.username if c.sales_manager else "",
            timezone.localtime(c.ist).strftime("%Y-%m-%d %H:%M:%S"), c.campaign.name if c.campaign else "",
        )])
        yield flush()
    try:
        from audit.services import record_event

        record_event(actor, "export", "Contact", "", {"rows": "streamed"})
    except ImportError:
        pass
