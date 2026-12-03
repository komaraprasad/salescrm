from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Admin (CEO/CBO)"
    SALES_HEAD = "sales_head", "Sales Head"
    SDE = "sde", "SDE"
    BDE = "bde", "BDE"


def _role(user):
    return getattr(user, "role", None)


def can_see_all(user) -> bool:
    return _role(user) in (Role.ADMIN, Role.SALES_HEAD)


def can_import(user) -> bool:
    # Ruling: every role may bulk upload; SDE/BDE rows are always owned by the uploader.
    return _role(user) in (Role.ADMIN, Role.SALES_HEAD, Role.SDE, Role.BDE)


def can_export(user) -> bool:
    return _role(user) in (Role.ADMIN, Role.SALES_HEAD)


def can_delete(user) -> bool:
    return _role(user) == Role.ADMIN


def can_assign(user) -> bool:
    return _role(user) in (Role.ADMIN, Role.SALES_HEAD)
