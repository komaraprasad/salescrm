from django.urls import path

from . import views

urlpatterns = [
    path("contacts/<int:contact_id>/activities/add/", views.activity_add, name="activity_add"),
    path("activities/<int:pk>/toggle/", views.task_toggle, name="task_toggle"),
]
