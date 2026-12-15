from django import forms

from accounts.models import User
from accounts.roles import can_assign

from .models import Contact


class ContactForm(forms.ModelForm):
    class Meta:
        model = Contact
        exclude = ["sales_manager", "ist", "deleted_at"]
        widgets = {"comment": forms.Textarea(attrs={"rows": 3})}
        labels = {"linkedin_url": "LinkedIn URL", "company_linkedin_url": "Company LinkedIn URL",
                  "alt_email": "Alternate email", "company_website": "Company website"}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if user is not None and not can_assign(user):
            del self.fields["sales_exec"]
        else:
            self.fields["sales_exec"].queryset = User.objects.filter(is_active=True).order_by("username")
        self.fields["email"].required = True
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "form-control")

    def clean(self):
        data = super().clean()
        # Run the same cleaning the importer uses so the form and bulk upload agree.
        probe = Contact(**{k: v for k, v in data.items() if k in {
            "email", "alt_email", "phone", "mobile", "alternate_mobile", "linkedin_url",
            "company_linkedin_url", "company_website"}})
        from django.core.exceptions import ValidationError

        try:
            probe.normalise()
        except ValidationError as exc:
            for field, msgs in exc.message_dict.items():
                if field in self.fields:
                    self.add_error(field, msgs)
        else:
            for k in ("email", "alt_email", "phone", "mobile", "alternate_mobile", "linkedin_url",
                      "company_linkedin_url", "company_website"):
                data[k] = getattr(probe, k)
            dup = Contact.objects.filter(email=probe.email, deleted_at__isnull=True)
            if self.instance.pk:
                dup = dup.exclude(pk=self.instance.pk)
            if dup.exists():
                self.add_error("email", "A contact with this email already exists.")
        return data
