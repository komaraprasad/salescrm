from django import template

from accounts.models import User

register = template.Library()


@register.filter
def exec_name(username):
    """Display name for a sales exec username: full name if set, else the username ("(unassigned)" stays as is)."""
    user = User.objects.filter(username=username).only("username", "first_name", "last_name").first()
    if user is None:
        return username
    return user.get_full_name() or user.username
