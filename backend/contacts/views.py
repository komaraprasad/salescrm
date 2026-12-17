import os
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.roles import can_assign, can_delete, can_export, can_import
from activities.models import Activity
from audit.services import record_event
from pipeline.models import Stage

from .exporter import export_contacts_csv
from .forms import ContactForm
from .importer import FIELD_LABELS, ImportFileError, import_contacts, rejected_rows_csv
from .models import Campaign, Contact, Location

REPORT_DIR = Path(settings.BASE_DIR) / "var" / "import_reports"


def _filtered(request):
    qs = Contact.objects.visible_to(request.user).select_related("sales_exec", "campaign", "location")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(
            Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
            | Q(company__icontains=q) | Q(account_name__icontains=q) | Q(mobile__icontains=q) | Q(phone__icontains=q)
        )
    for param, field in (("campaign", "campaign_id"), ("exec", "sales_exec_id"), ("location", "location_id")):
        val = request.GET.get(param, "")
        if val == "none":
            qs = qs.filter(**{field + "__isnull": True})
        elif val.isdigit():
            qs = qs.filter(**{field: int(val)})
    for param in ("designation", "company"):
        val = request.GET.get(param, "").strip()[:100]
        if val:
            qs = qs.filter(**{param + "__icontains": val})
    start, end = _ist_day_start(request.GET.get("created_from")), _ist_day_start(request.GET.get("created_to"))
    if start:
        qs = qs.filter(ist__gte=start)
    if end:  # the "to" date is inclusive: before the start of the next IST day
        qs = qs.filter(ist__lt=end + timedelta(days=1))
    if request.GET.get("no_activity") == "1":
        qs = qs.exclude(Exists(Activity.objects.filter(contact=OuterRef("pk"))))
    return qs


def _ist_day_start(value):
    """Start of the given YYYY-MM-DD day in the CRM's time zone (IST), or None if missing/invalid."""
    try:
        return timezone.make_aware(datetime.combine(date.fromisoformat((value or "").strip()), datetime.min.time()))
    except ValueError:
        return None


@login_required
def contact_list(request):
    qs = _filtered(request)
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "contacts/list.html", {
        "page": page, "qs": params.urlencode(), "campaigns": Campaign.objects.all(),
        "locations": Location.objects.all(),
        "execs": User.objects.filter(is_active=True).order_by("username") if can_assign(request.user) else [],
        "f": request.GET,
    })


@login_required
def contact_detail(request, pk):
    c = get_object_or_404(Contact.objects.visible_to(request.user).select_related("sales_exec", "sales_manager", "campaign", "location"), pk=pk)
    return render(request, "contacts/detail.html", {
        "c": c, "activities": c.activities.select_related("created_by")[:100],
        "deals": c.deals.select_related("stage"), "stages": Stage.objects.all(),
    })


@login_required
def contact_create(request):
    form = ContactForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        c = form.save(commit=False)
        if not can_assign(request.user):
            c.sales_exec = request.user
        c.save()
        messages.success(request, "Contact created.")
        return redirect("contact_detail", pk=c.pk)
    return render(request, "contacts/form.html", {"form": form, "title": "New contact"})


@login_required
def contact_edit(request, pk):
    c = get_object_or_404(Contact.objects.visible_to(request.user), pk=pk)
    form = ContactForm(request.POST or None, instance=c, user=request.user)
    if request.method == "POST" and form.is_valid():
        c = form.save(commit=False)
        c.sales_manager = c.sales_exec.manager if c.sales_exec_id else None
        c.save()
        messages.success(request, "Contact saved.")
        return redirect("contact_detail", pk=c.pk)
    return render(request, "contacts/form.html", {"form": form, "title": c.full_name or c.email, "c": c})


@login_required
@require_POST
def contact_delete(request, pk):
    if not can_delete(request.user):
        raise PermissionDenied
    c = get_object_or_404(Contact.objects.visible_to(request.user), pk=pk)
    c.soft_delete(request.user)
    messages.success(request, "Contact deleted.")
    return redirect("contact_list")


@login_required
@require_POST
def bulk_action(request):
    """Bulk assign (Admin/Sales Head) or bulk delete (Admin) for ticked rows or every row matching the filter."""
    action = request.POST.get("action")
    if action == "assign" and not can_assign(request.user) or action == "delete" and not can_delete(request.user):
        raise PermissionDenied
    if action not in ("assign", "delete"):
        raise Http404
    if request.POST.get("scope") == "all":
        qs = _filtered(request)  # filters come from the hidden copy of the query string
    else:
        ids = [int(i) for i in request.POST.getlist("ids") if i.isdigit()]
        qs = Contact.objects.visible_to(request.user).filter(pk__in=ids)
    n = qs.count()
    if n == 0:
        messages.warning(request, "No contacts selected.")
    elif action == "assign":
        owner_id = request.POST.get("owner", "")
        owner = User.objects.filter(pk=owner_id, is_active=True).first() if owner_id.isdecimal() else None
        if owner is None:
            messages.error(request, "Choose a person to assign to, then click Assign again.")
        else:
            qs.update(sales_exec=owner, sales_manager=owner.manager)
            record_event(request.user, "update", "Contact", "", {"bulk_assign": n, "to": owner.username})
            messages.success(request, f"{n:,} contact{'' if n == 1 else 's'} assigned to {owner}.")
    else:
        qs.update(deleted_at=timezone.now())
        record_event(request.user, "delete", "Contact", "", {"bulk_delete": n})
        messages.success(request, f"{n:,} contact{'' if n == 1 else 's'} deleted.")
    nxt = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        nxt = "contact_list"
    return redirect(nxt)


@login_required
def contact_import(request):
    if not can_import(request.user):
        raise PermissionDenied
    ctx = {"max_rows": getattr(settings, "MAX_IMPORT_ROWS", 250_000), "can_create_lookups": can_assign(request.user)}
    if request.method == "POST":
        f = request.FILES.get("file")
        if not f:
            ctx["error"] = "Choose a CSV or Excel file first."
        else:
            started = time.time()
            try:
                report = import_contacts(f, f.name, request.user, create_lookups=bool(request.POST.get("create_lookups")),
                                         update_existing=bool(request.POST.get("update_existing")))
            except ImportFileError as exc:
                ctx["error"] = str(exc)
            else:
                ctx.update(report=report, seconds=round(time.time() - started, 1),
                           rejected_preview=report.rejected[:50], duplicates_preview=report.duplicates[:20])
                if report.rejected or report.duplicates:
                    REPORT_DIR.mkdir(parents=True, exist_ok=True)
                    for old in REPORT_DIR.glob("*.csv"):  # tidy files older than a day
                        if time.time() - old.stat().st_mtime > 86400:
                            old.unlink(missing_ok=True)
                    token = uuid.uuid4().hex
                    (REPORT_DIR / f"{token}.csv").write_text(rejected_rows_csv(report), encoding="utf-8-sig")
                    request.session["import_report"] = token
    return render(request, "contacts/import.html", ctx)


@login_required
def import_report_download(request):
    token = request.session.get("import_report", "")
    path = REPORT_DIR / f"{token}.csv"
    if not token.isalnum() or not path.exists():
        raise Http404
    return FileResponse(open(path, "rb"), as_attachment=True, filename="rejected_and_duplicate_rows.csv")


@login_required
def import_template(request):
    resp = HttpResponse("﻿" + ",".join(FIELD_LABELS) + "\n", content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="contacts_template.csv"'
    return resp


@login_required
def contact_export(request):
    if not can_export(request.user):
        raise PermissionDenied
    resp = StreamingHttpResponse(export_contacts_csv(_filtered(request), request.user), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="contacts.csv"'
    return resp

