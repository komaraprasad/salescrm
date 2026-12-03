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
fi
