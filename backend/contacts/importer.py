"""Bulk upload of contacts from CSV or Excel (.xlsx). Built for ~200,000 rows."""
import csv
import io
import re
from dataclasses import dataclass, field

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction

from accounts.models import User
from accounts.roles import can_assign, can_import

from .models import CURRENCIES, Campaign, Contact, Location
from .normalize import (
    normalize_email,
    normalize_linkedin,
    normalize_phone,
    normalize_website,
)

BATCH = 1000
FIELD_LABELS = [
    "Account Name", "Company", "First Name", "Last Name", "Email", "Alt Email", "Phone", "Mobile",
    "Alternate Mobile", "Linkedin Url", "Designation", "Company Website", "Location",
    "Company Linkedin URL", "Currency", "Comment", "Sales Exec", "Sales Manager", "IST", "Campaign",
]


def _key(text) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


HEADER_ALIASES = {_key(label): _key(label) for label in FIELD_LABELS}
HEADER_ALIASES["companylinekdinurl"] = "companylinkedinurl"  # manager's spelling
HEADER_ALIASES["linkedin"] = "linkedinurl"
FIELD_BY_KEY = {
    "accountname": "account_name", "company": "company", "firstname": "first_name", "lastname": "last_name",
    "email": "email", "altemail": "alt_email", "phone": "phone", "mobile": "mobile",
    "alternatemobile": "alternate_mobile", "linkedinurl": "linkedin_url", "designation": "designation",
    "companywebsite": "company_website", "location": "location", "companylinkedinurl": "company_linkedin_url",
    "currency": "currency", "comment": "comment", "salesexec": "sales_exec", "salesmanager": "sales_manager",
    "ist": "ist", "campaign": "campaign",
}
TEXT_FIELDS = ["account_name", "company", "first_name", "last_name", "designation", "comment"]
# Fields an "update existing" upload may overwrite (stored attribute names). Email, Sales Manager and IST are never taken
# from the file; Sales Manager follows the Sales Exec.
UPDATABLE = TEXT_FIELDS + ["alt_email", "phone", "mobile", "alternate_mobile", "linkedin_url", "company_linkedin_url",
                           "company_website", "currency", "campaign_id", "location_id", "sales_exec_id"]
UPDATABLE_SOURCES = [f[:-3] if f.endswith("_id") else f for f in UPDATABLE]  # names used by get()
ATTR_BY_FIELD = {"campaign": "campaign_id", "location": "location_id", "sales_exec": "sales_exec_id"}
CURRENCY_CODES = {c for c, _ in CURRENCIES}
# Longest text each column can hold. PostgreSQL refuses longer values, which would fail the whole upload.
LABEL_BY_FIELD = dict(zip(FIELD_BY_KEY.values(), FIELD_LABELS))
MAX_LENGTH = {f: Contact._meta.get_field(f).max_length for f in (
    "account_name", "company", "first_name", "last_name", "designation", "linkedin_url", "company_linkedin_url",
    "company_website")}


class ImportFileError(Exception):
    """The file as a whole cannot be imported (unreadable, no Email column, too big)."""


@dataclass
class RowIssue:
    row: int
    email: str
    reason: str
    raw: dict = field(default_factory=dict)


@dataclass
class ImportReport:
    total_rows: int = 0
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    duplicates: list = field(default_factory=list)
    rejected: list = field(default_factory=list)
    notes: list = field(default_factory=list)


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    text = str(v).replace("\x00", "").strip()  # PostgreSQL cannot store NUL characters
    return text[1:].strip() if text.startswith("'") else text  # Excel's text-marker apostrophe


def _check_length(field_name, value, limit):
    if len(value) > limit:
        raise ValueError(f"{LABEL_BY_FIELD[field_name]} is too long ({len(value):,} characters, the limit is {limit})")


def _read_rows(file, filename: str):
    data = file.read()
    if not data or not data.strip(b"\x00 \r\n"):
        raise ImportFileError("The file is empty.")
    if filename.lower().endswith((".xlsx", ".xlsm")):
        import openpyxl

        try:
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            ws = wb.worksheets[0]
        except Exception:
            raise ImportFileError("This does not look like a valid Excel (.xlsx) file.") from None
        return ws.iter_rows(values_only=True)
    if data[:2] == b"PK":
        raise ImportFileError("This looks like an Excel file; use a .xlsx extension or save it as CSV.")
    if b"\x00" in data[:4096]:
        raise ImportFileError("This does not look like a CSV text file.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    return csv.reader(io.StringIO(text, newline=""))


def import_contacts(file, filename: str, actor, create_lookups: bool = False,
                    update_existing: bool = False) -> ImportReport:
    if not can_import(actor):
        raise PermissionDenied("You are not allowed to import contacts.")
    manager_role = can_assign(actor)
    create_lookups = bool(create_lookups and manager_role)
    max_rows = getattr(settings, "MAX_IMPORT_ROWS", 250_000)

    rows = iter(_read_rows(file, filename or ""))
    try:
        header = next(rows)
    except StopIteration:
        raise ImportFileError("The file is empty.") from None
    cols = {}
    unknown = []
    for idx, h in enumerate(header):
        k = HEADER_ALIASES.get(_key(h))
        if k and FIELD_BY_KEY[k] not in cols:
            cols[FIELD_BY_KEY[k]] = idx
        elif _key(h):
            unknown.append(str(h))
    if "email" not in cols:
        raise ImportFileError("The file has no 'Email' column. Download the template and try again.")

    report = ImportReport()
    if unknown:
        report.notes.append("Ignored unknown columns: " + ", ".join(unknown))
    if "sales_manager" in cols:
        report.notes.append("'Sales Manager' column ignored: it is set from the Sales Exec's manager.")
    if "ist" in cols:
        report.notes.append("'IST' column ignored: it is filled automatically with the upload time.")
    if not manager_role and "sales_exec" in cols:
        report.notes.append("'Sales Exec' column ignored: your uploads are assigned to you.")

    users = {}
    for u in User.objects.filter(is_active=True).select_related("manager"):
        for k in {u.username.lower(), (u.email or "").lower(), u.get_full_name().lower()} - {""}:
            users.setdefault(k, u)
    campaigns = {c.name.lower(): c for c in Campaign.objects.all()}
    locations = {l.name.lower(): l for l in Location.objects.all()}
    seen = set()
    batch = []  # (row_no, Contact, raw, fields filled in the file)

    def raw_dict(r):
        return {FIELD_LABELS[i]: _cell(r[cols[f]]) if cols.get(f, 10**9) < len(r) else ""
                for i, f in enumerate(FIELD_BY_KEY.values())}

    def flush():
        if not batch:
            return
        emails = [c.email for _, c, _, _ in batch]
        existing = {x.email: x for x in Contact.objects.filter(email__in=emails, deleted_at__isnull=True)}
        fresh, changed, changed_fields = [], [], set()
        for row_no, c, raw, filled in batch:
            old = existing.get(c.email)
            if old is None:
                fresh.append((row_no, c, raw))
            elif not update_existing:
                report.duplicates.append(RowIssue(row_no, c.email, "Already in the CRM", raw))
            elif not manager_role and old.sales_exec_id != actor.pk:
                report.duplicates.append(RowIssue(row_no, c.email, "Belongs to another user", raw))
            else:
                diff = [a for a in filled if getattr(old, a) != getattr(c, a)]
                if not diff:
                    report.unchanged += 1
                    continue
                for a in diff:
                    setattr(old, a, getattr(c, a))
                if "sales_exec_id" in diff:
                    old.sales_manager_id = c.sales_manager_id
                    diff.append("sales_manager_id")
                changed.append(old)
                changed_fields.update(diff)
        if changed:  # write only the columns that changed somewhere in this batch
            Contact.objects.bulk_update(changed, sorted(changed_fields), batch_size=BATCH)
            report.updated += len(changed)
        try:
            with transaction.atomic():
                Contact.objects.bulk_create([c for _, c, _ in fresh], batch_size=BATCH)
            report.created += len(fresh)
        except IntegrityError:  # someone else inserted the same email meanwhile: go row by row
            for row_no, c, raw in fresh:
                try:
                    with transaction.atomic():
                        c.pk = None
                        c.save()
                    report.created += 1
                except IntegrityError:
                    report.duplicates.append(RowIssue(row_no, c.email, "Already in the CRM", raw))
        batch.clear()

    with transaction.atomic():
        for row_no, r in enumerate(rows, start=2):
            r = list(r)
            if not any(_cell(v) for v in r):
                continue
            report.total_rows += 1
            if report.total_rows > max_rows:
                raise ImportFileError(f"The file has more than {max_rows:,} rows. Split it and upload in parts.")

            def get(f):
                i = cols.get(f)
                return _cell(r[i]) if i is not None and i < len(r) else ""

            raw = raw_dict(r)
            filled = [ATTR_BY_FIELD.get(f, f) for f in UPDATABLE_SOURCES if get(f)]
            if not manager_role:
                filled = [a for a in filled if a != "sales_exec_id"]
            try:
                c = Contact()
                for f in TEXT_FIELDS:
                    setattr(c, f, get(f))
                c.email = normalize_email(get("email"))
                if not c.email:
                    raise ValueError("Email is required")
                c.alt_email = normalize_email(get("alt_email"))
                c.phone = normalize_phone(get("phone"))
                c.mobile = normalize_phone(get("mobile"))
                c.alternate_mobile = normalize_phone(get("alternate_mobile"))
                c.linkedin_url = normalize_linkedin(get("linkedin_url"))
                c.company_linkedin_url = normalize_linkedin(get("company_linkedin_url"))
                c.company_website = normalize_website(get("company_website"))
                for f, limit in MAX_LENGTH.items():
                    _check_length(f, getattr(c, f), limit)
                cur = get("currency").upper()
                if cur and cur not in CURRENCY_CODES:
                    raise ValueError(f"Unknown currency {cur!r}")
                c.currency = cur
                for name, store, model, attr in (
                    (get("campaign"), campaigns, Campaign, "campaign"),
                    (get("location"), locations, Location, "location"),
                ):
                    if name:
                        obj = store.get(name.lower())
                        if obj is None:
                            if not create_lookups:
                                raise ValueError(f"Unknown {attr} {name!r}")
                            _check_length(attr, name, model._meta.get_field("name").max_length)
                            obj, _ = model.objects.get_or_create(name=name)
                            store[name.lower()] = obj
                        setattr(c, attr, obj)
                if manager_role:
                    who = get("sales_exec")
                    if who:
                        owner = users.get(who.lower())
                        if owner is None:
                            raise ValueError(f"Unknown Sales Exec {who!r}")
                        c.sales_exec = owner
                else:
                    c.sales_exec = actor
                if c.sales_exec_id:
                    c.sales_manager_id = (c.sales_exec.manager_id)
            except ValueError as exc:
                report.rejected.append(RowIssue(row_no, get("email"), str(exc), raw))
                continue
            if c.email in seen:
                report.duplicates.append(RowIssue(row_no, c.email, "Repeated inside this file", raw))
                continue
            seen.add(c.email)
            batch.append((row_no, c, raw, filled))
            if len(batch) >= BATCH:
                flush()
        flush()

    try:
        from audit.services import record_event

        record_event(actor, "import", "Contact", "", {
            "filename": filename, "created": report.created,
            "duplicates": len(report.duplicates), "rejected": len(report.rejected),
            "update_existing": bool(update_existing), "updated": report.updated, "unchanged": report.unchanged,
        })
    except ImportError:
        pass
    return report


def rejected_rows_csv(report: ImportReport) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(FIELD_LABELS + ["Row", "Reason"])
    for issue in report.rejected + report.duplicates:
        w.writerow([_safe(issue.raw.get(l, "")) for l in FIELD_LABELS] + [issue.row, issue.reason])
    return out.getvalue()


def _safe(v: str) -> str:
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v
