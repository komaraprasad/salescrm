from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.roles import can_see_all
from contacts.models import Contact

from .models import Deal, Stage

CARDS_PER_STAGE = 50

@login_required
def kanban(request):
    deals = Deal.objects.visible_to(request.user).select_related("contact", "contact__sales_exec", "stage")
    owner = request.GET.get("owner", "")
    if owner.isdigit() and can_see_all(request.user):
        deals = deals.filter(contact__sales_exec_id=int(owner))
    # Count and total every deal per stage in the database; load only the newest CARDS_PER_STAGE cards per column.
    totals = {row["stage_id"]: row for row in deals.order_by().values("stage_id").annotate(n=Count("id"), total=Sum("value"))}
    columns = []
    for stage in Stage.objects.all():
        t = totals.get(stage.id, {})
        count = t.get("n", 0)
        cards = list(deals.filter(stage=stage).order_by("-created_at", "-id")[:CARDS_PER_STAGE]) if count else []
        columns.append({"stage": stage, "deals": cards, "count": count, "total": t.get("total") or Decimal(0),
                        "capped": count > len(cards)})
    return render(request, "pipeline/kanban.html", {
        "columns": columns, "owner": owner,
        "owners": User.objects.filter(is_active=True) if can_see_all(request.user) else [],
    })


@login_required
@require_POST
def deal_move(request, deal_id):
    deal = get_object_or_404(Deal.objects.visible_to(request.user), pk=deal_id)
    stage = get_object_or_404(Stage, pk=request.POST.get("stage_id"))
    deal.move_to(stage)
    return JsonResponse({"ok": True, "stage": stage.name, "closed": deal.closed_at is not None})


@login_required
@require_POST
def deal_create(request, contact_id):
    contact = get_object_or_404(Contact.objects.visible_to(request.user), pk=contact_id)
    title = request.POST.get("title", "").strip() or f"Deal with {contact.company or contact.email}"
    try:
        value = Decimal(request.POST.get("value") or 0)
    except InvalidOperation:
        messages.error(request, "Deal value must be a number.")
        return redirect("contact_detail", pk=contact.pk)
    if value < 0:
        messages.error(request, "Deal value cannot be negative.")
        return redirect("contact_detail", pk=contact.pk)
    stage = Stage.objects.filter(pk=request.POST.get("stage_id")).first() or Stage.objects.first()
    Deal.objects.create(contact=contact, title=title[:200], value=value, stage=stage, owner=contact.sales_exec or request.user)
    messages.success(request, "Deal added to the pipeline.")
    return redirect("contact_detail", pk=contact.pk)
