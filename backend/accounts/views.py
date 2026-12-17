from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import ValidationError
from django.urls import reverse_lazy

from .lockout import WINDOW, is_locked


class LoginForm(AuthenticationForm):
    def get_invalid_login_error(self):
        if is_locked(self.cleaned_data.get("username")):
            minutes = int(WINDOW.total_seconds() // 60)
            return ValidationError(f"Too many wrong passwords. Wait {minutes} minutes, then try again.", code="locked")
        return ValidationError("Wrong username or password.", code="invalid_login")


class LoginView(auth_views.LoginView):
    template_name = "login.html"
    authentication_form = LoginForm


class ChangePasswordView(SuccessMessageMixin, auth_views.PasswordChangeView):
    """Any logged-in user changes their own password (they stay logged in)."""
    template_name = "password_change.html"
    success_url = reverse_lazy("contact_list")
    success_message = "Your password has been changed."
