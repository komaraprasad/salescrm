from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group

from .models import User

# Access in this CRM comes from each user's Role, not Django groups, so hide Groups to avoid confusion.
admin.site.unregister(Group)


@admin.register(User)
class CRMUserAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "email", "role", "manager", "is_active")
    list_filter = ("role", "is_active")
    fieldsets = UserAdmin.fieldsets + (("CRM", {"fields": ("role", "manager")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("CRM", {"fields": ("role", "manager")}),)
