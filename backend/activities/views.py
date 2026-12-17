from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from django.views.decorators.http import require_POST

from contacts.models import Contact

from .models import Activity


@login_required
@require_POST
def activity_add(request, contact_id):
    contact = get_object_or_404(Contact.objects.visible_to(request.user), pk=contact_id)
    body = request.POST.get("body", "").strip()
    kind = request.POST.get("kind", "note")
    if not body or kind not in ("note", "call", "task"):
        messages.error(request, "Write something before saving.")
        return redirect("contact_detail", pk=contact.pk)
    due = None
    if request.POST.get("due_at"):
        try:
            due = parse_datetime(request.POST["due_at"])
        except ValueError:  # right format but impossible, e.g. month 13
            due = None
        if due is None:
            messages.error(request, "That due date is not valid.")
            return redirect("contact_detail", pk=contact.pk)
        if timezone.is_naive(due):
            due = timezone.make_aware(due)
    Activity.objects.create(contact=contact, kind=kind, body=body, due_at=due, created_by=request.user)
    return redirect("contact_detail", pk=contact.pk)


@login_required
@require_POST
def task_toggle(request, pk):
    a = get_object_or_404(Activity.objects.visible_to(request.user), pk=pk, kind="task")
    a.done = not a.done
    a.save(update_fields=["done"])
    return redirect("contact_detail", pk=a.contact_id)
