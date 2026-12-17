from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path

from accounts.views import ChangePasswordView, LoginView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("password/", ChangePasswordView.as_view(), name="password_change"),
    path("", include("contacts.urls")),
    path("", include("pipeline.urls")),
    path("", include("activities.urls")),
    path("", include("reports.urls")),
]
