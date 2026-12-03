#!/usr/bin/env bash
# Render build step (see render.yaml): install packages, collect static files, update the database,
# and create the first Admin login once if DJANGO_SUPERUSER_USERNAME / DJANGO_SUPERUSER_PASSWORD are set.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput

if [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
  # Creates the Admin only if that username doesn't exist yet; never changes an existing user's password.
  python manage.py createsuperuser --noinput 2>/dev/null && echo "First Admin '$DJANGO_SUPERUSER_USERNAME' created." \
    || echo "Admin '$DJANGO_SUPERUSER_USERNAME' already exists; left unchanged."

  # One-off recovery: set DJANGO_SUPERUSER_RESET=1 in Render to reset that Admin's password to
  # DJANGO_SUPERUSER_PASSWORD on the next deploy, then delete DJANGO_SUPERUSER_RESET again.
  if [ "${DJANGO_SUPERUSER_RESET:-}" = "1" ]; then
    python manage.py shell -c "
import os
from django.contrib.auth import get_user_model
u = get_user_model().objects.get(username=os.environ['DJANGO_SUPERUSER_USERNAME'])
u.set_password(os.environ['DJANGO_SUPERUSER_PASSWORD'])
u.is_active = u.is_staff = u.is_superuser = True
u.save()
print(f\"Password reset for Admin '{u.username}'.\")
"
  fi
fi
