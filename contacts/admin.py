from django.contrib import admin, messages

from audit.services import record_event

from .models import Campaign, Contact, Location

admin.site.register(Campaign)
admin.site.register(Location)


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("email", "first_name", "last_name", "company", "sales_exec", "campaign", "deleted_at")
    list_filter = (("deleted_at", admin.EmptyFieldListFilter),)
    search_fields = ("email", "first_name", "last_name", "company")
    actions = ["restore_contacts"]

    @admin.action(description="Restore selected contacts", permissions=["change"])
    def restore_contacts(self, request, queryset):
        """Undo a soft delete. A contact is skipped if another active contact already uses its email."""
        restored, skipped = 0, []
        for c in queryset.filter(deleted_at__isnull=False):
            if Contact.objects.filter(email=c.email, deleted_at__isnull=True).exists():
                skipped.append(c.email)
                continue
            Contact.objects.filter(pk=c.pk).update(deleted_at=None)
            record_event(request.user, "update", "Contact", c.pk, {"deleted_at": [str(c.deleted_at), None]})
            restored += 1
        self.message_user(request, f"{restored} contact{'' if restored == 1 else 's'} restored.", messages.SUCCESS)
        if skipped:
            self.message_user(request, "Not restored because an active contact already uses the email: "
                              + ", ".join(skipped), messages.WARNING)
