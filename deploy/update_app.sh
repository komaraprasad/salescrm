#!/usr/bin/env bash
# Install a new version of SalesCRM on the server without touching the database or settings.
#
#   Usage (on the server):  sudo bash update_app.sh ~/salescrm.tar.gz
#
# Backs up the database first, replaces the code, installs packages, applies migrations and restarts the app.
set -euo pipefail
BUNDLE="${1:?give the path of the uploaded salescrm.tar.gz}"
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
ROOT=/srv/salescrm; APP=$ROOT/app; ENVF=/etc/salescrm.env

echo "==> Backing up the database first"
/usr/local/bin/salescrm-backup

echo "==> Replacing the code (keeping upload reports in var/)"
find "$APP" -mindepth 1 -maxdepth 1 ! -name var -exec rm -rf {} +
tar -xzf "$BUNDLE" -C "$APP"
chown -R salescrm:www-data "$APP"

echo "==> Packages, migrations, static files"
sudo -u salescrm "$ROOT/venv/bin/pip" install -r "$APP/requirements.txt"
run() { sudo -u salescrm bash -c "set -a; . $ENVF; set +a; cd $APP; $ROOT/venv/bin/python manage.py $*"; }
run migrate --noinput
run collectstatic --noinput

echo "==> Restarting"
systemctl restart salescrm
systemctl --no-pager --lines=3 status salescrm
echo "Updated."
