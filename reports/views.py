from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from . import queries


@login_required
def dashboard(request):
    u = request.user
    unattended = queries.unattended_leads(u)
    return render(request, "reports/dashboard.html", {
        "win_loss": queries.win_loss(u), "per_campaign": queries.leads_per_campaign(u),
        "per_exec": queries.leads_per_exec(u), "unattended_count": unattended.count(),
        "unattended": unattended.select_related("sales_exec")[:25],
    })
