from django.urls import path

from . import views

urlpatterns = [
    path("pipeline/", views.kanban, name="kanban"),
    path("pipeline/deals/<int:deal_id>/move/", views.deal_move, name="deal_move"),
    path("contacts/<int:contact_id>/deals/add/", views.deal_create, name="deal_create"),
]
