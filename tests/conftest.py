import pytest
from accounts.models import User
from accounts.roles import Role


@pytest.fixture
def users(db):
    admin = User.objects.create_user("admin", password="pw", role=Role.ADMIN)
    head = User.objects.create_user("head", password="pw", role=Role.SALES_HEAD)
    bde1 = User.objects.create_user("bde1", password="pw", role=Role.BDE, manager=head)
    bde2 = User.objects.create_user("bde2", password="pw", role=Role.BDE, manager=head)
    sde = User.objects.create_user("sde1", password="pw", role=Role.SDE, manager=head)
    return dict(admin=admin, head=head, bde1=bde1, bde2=bde2, sde=sde)
