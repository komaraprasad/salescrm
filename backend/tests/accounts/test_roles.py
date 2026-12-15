import pytest
from accounts.models import User
from accounts.roles import Role, can_see_all, can_import, can_export, can_delete


def mk(role):
    return User(username=role, role=role)


def test_admin_can_do_everything():
    u = mk(Role.ADMIN)
    assert can_see_all(u) and can_import(u) and can_export(u) and can_delete(u)


def test_sales_head_can_see_import_export_but_not_delete():
    u = mk(Role.SALES_HEAD)
    assert can_see_all(u) and can_import(u) and can_export(u)
    assert not can_delete(u)


@pytest.mark.parametrize("role", [Role.SDE, Role.BDE])
def test_sde_and_bde_import_own_only_no_export_delete_or_see_all(role):
    u = mk(role)
    assert can_import(u)  # ruling: everyone may bulk upload; rows are owned by uploader
    assert not (can_see_all(u) or can_export(u) or can_delete(u))


@pytest.mark.django_db
def test_createsuperuser_becomes_admin_role():
    u = User.objects.create_superuser("root", password="pw")
    assert u.role == Role.ADMIN and u.is_staff


@pytest.mark.django_db
def test_demoting_an_admin_actually_demotes():
    u = User.objects.create_user("boss", password="pw", role=Role.ADMIN)
    assert u.is_superuser
    u.role = Role.BDE
    u.save()
    u.refresh_from_db()
    assert u.role == Role.BDE and not u.is_superuser and not u.is_staff
