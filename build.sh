#!/usr/bin/env bash
# Render build step (see render.yaml): install packages, collect static files, update the database,
# and create the first Admin login once if DJANGO_SUPERUSER_USERNAME / DJANGO_SUPERUSER_PASSWORD are set.
set -o errexit
cd "$(dirname "$0")/backend"  # manage.py and requirements.txt live here

pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput

if [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
  # Creates the first Admin if that username doesn't exist yet (email optional). An existing user's password is
  # changed only when DJANGO_SUPERUSER_RESET=1 (one-off recovery: delete that variable again afterwards).
  python manage.py shell -c "
import os
from django.contrib.auth import get_user_model
from accounts.roles import Role
User = get_user_model()
name = os.environ['DJANGO_SUPERUSER_USERNAME'].strip()
pw = os.environ['DJANGO_SUPERUSER_PASSWORD'].strip()
u = User.objects.filter(username=name).first()
if u is None:
    User.objects.create_superuser(name, os.environ.get('DJANGO_SUPERUSER_EMAIL', '').strip(), pw)
    print(f\"First Admin '{name}' created.\")
elif os.environ.get('DJANGO_SUPERUSER_RESET') == '1':
    u.set_password(pw); u.role = Role.ADMIN; u.is_active = True; u.save()
    print(f\"Password reset for Admin '{name}'.\")
else:
    print(f\"Admin '{name}' already exists; left unchanged.\")
"
fi
