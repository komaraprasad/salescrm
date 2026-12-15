from django.urls import path

from . import views

urlpatterns = [
    path("", views.contact_list, name="contact_list"),
    path("contacts/new/", views.contact_create, name="contact_create"),
    path("contacts/import/", views.contact_import, name="contact_import"),
    path("contacts/import/template.csv", views.import_template, name="import_template"),
    path("contacts/import/report.csv", views.import_report_download, name="import_report"),
    path("contacts/export/", views.contact_export, name="contact_export"),
    path("contacts/bulk/", views.bulk_action, name="bulk_action"),
    path("contacts/<int:pk>/", views.contact_detail, name="contact_detail"),
    path("contacts/<int:pk>/edit/", views.contact_edit, name="contact_edit"),
    path("contacts/<int:pk>/delete/", views.contact_delete, name="contact_delete"),
]
