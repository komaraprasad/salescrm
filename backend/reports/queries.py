from datetime import timedelta

from django.conf import settings
from django.db.models import Count
from django.utils import timezone

from contacts.models import Contact
from pipeline.models import Deal


def win_loss(user) -> dict:
    deals = Deal.objects.visible_to(user)
    return {
        "won": deals.filter(stage__is_won=True).count(),
        "lost": deals.filter(stage__is_lost=True).count(),
        "open": deals.filter(stage__is_won=False, stage__is_lost=False).count(),
    }


def leads_per_campaign(user) -> list:
    rows = Contact.objects.visible_to(user).values_list("campaign__name").annotate(n=Count("id")).order_by("-n")
    return [(name or "(no campaign)", n) for name, n in rows]


def leads_per_exec(user) -> list:
    rows = Contact.objects.visible_to(user).values_list("sales_exec__username").annotate(n=Count("id")).order_by("-n")
    return [(name or "(unassigned)", n) for name, n in rows]


def unattended_leads(user):
    cutoff = timezone.now() - timedelta(days=getattr(settings, "UNATTENDED_DAYS", 3))
    return Contact.objects.visible_to(user).filter(ist__lt=cutoff, activities__isnull=True)
