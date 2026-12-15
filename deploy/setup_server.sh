#!/usr/bin/env bash
# One-time setup of SalesCRM on a fresh Oracle Cloud "Always Free" Ubuntu 24.04 server.
#
#   Usage (on the server):  sudo bash setup_server.sh <your-domain> <your-email> ~/salescrm.tar.gz
#   Example:                sudo bash setup_server.sh mycrm.duckdns.org me@example.com ~/salescrm.tar.gz
#
# It installs PostgreSQL, nginx and certbot, opens ports 80/443, creates the database and a private settings file,
# installs the app with gunicorn, gets a free HTTPS certificate and schedules nightly database backups.
# Safe to run again: existing database, password and secret key are kept.
set -euo pipefail

DOMAIN="${1:?give your domain name, e.g. mycrm.duckdns.org}"
EMAIL="${2:?give an email address for the HTTPS certificate notices}"
BUNDLE="${3:?give the path of the uploaded salescrm.tar.gz}"
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
[ -f "$BUNDLE" ] || { echo "Bundle not found: $BUNDLE"; exit 1; }

ROOT=/srv/salescrm
APP=$ROOT/app
ENVF=/etc/salescrm.env
HERE="$(cd "$(dirname "$0")" && pwd)"
step() { echo; echo "==> $*"; }

step "1/9 Installing system packages (PostgreSQL, nginx, certbot, Python)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3-venv python3-pip postgresql nginx certbot python3-certbot-nginx iptables-persistent openssl

step "2/9 Opening ports 80 and 443 in the server firewall (Oracle images block them by default)"
for port in 80 443; do
  if ! iptables -C INPUT -m state --state NEW -p tcp --dport "$port" -j ACCEPT 2>/dev/null; then
    reject_at="$(iptables -L INPUT --line-numbers -n | awk '$2=="REJECT"{print $1; exit}')"
    if [ -n "$reject_at" ]; then
      iptables -I INPUT "$reject_at" -m state --state NEW -p tcp --dport "$port" -j ACCEPT  # before the catch-all REJECT
    else
      iptables -A INPUT -m state --state NEW -p tcp --dport "$port" -j ACCEPT
    fi
  fi
done
netfilter-persistent save

step "3/9 Creating the app user and folders"
id salescrm >/dev/null 2>&1 || useradd --system --home "$ROOT" --shell /usr/sbin/nologin --gid www-data salescrm
mkdir -p "$APP" "$ROOT/backups"
tar -xzf "$BUNDLE" -C "$APP"
mkdir -p "$APP/backend/var/import_reports"
chown -R salescrm:www-data "$ROOT"

step "4/9 Creating the PostgreSQL database"
if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='salescrm'" | grep -q 1; then
  DBPASS="$(openssl rand -hex 24)"
  sudo -u postgres psql -c "CREATE USER salescrm WITH PASSWORD '$DBPASS';"
  sudo -u postgres psql -c "CREATE DATABASE salescrm OWNER salescrm;"
  sudo -u postgres psql -d salescrm -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"  # fast text search
else
  DBPASS=""
fi

step "5/9 Writing the private settings file $ENVF"
if [ ! -f "$ENVF" ]; then
  [ -n "$DBPASS" ] || { echo "Database user exists but $ENVF is missing; set DATABASE_URL in it by hand."; exit 1; }
  SECRET="$(openssl rand -base64 48 | tr -d '\n/+=')"
  sed -e "s|DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=$SECRET|" \
      -e "s|postgres://salescrm:__GENERATED_BY_SETUP__@|postgres://salescrm:$DBPASS@|" \
      -e "s|__DOMAIN__|$DOMAIN|g" "$HERE/salescrm.env.example" > "$ENVF"
fi
chown root:www-data "$ENVF"
chmod 640 "$ENVF"

step "6/9 Installing Python packages and preparing the app"
[ -d "$ROOT/venv" ] || sudo -u salescrm python3 -m venv "$ROOT/venv"
sudo -u salescrm "$ROOT/venv/bin/pip" install --upgrade pip
sudo -u salescrm "$ROOT/venv/bin/pip" install -r "$APP/backend/requirements.txt"
run() { sudo -u salescrm bash -c "set -a; . $ENVF; set +a; cd $APP/backend; $ROOT/venv/bin/python manage.py $*"; }
run migrate --noinput
run collectstatic --noinput

step "7/9 Starting the app (gunicorn under systemd)"
cp "$HERE/salescrm.service" /etc/systemd/system/salescrm.service
systemctl daemon-reload
systemctl enable --now salescrm
systemctl restart salescrm

step "8/9 Configuring nginx"
sed "s|__DOMAIN__|$DOMAIN|g" "$HERE/nginx-salescrm.conf" > /etc/nginx/sites-available/salescrm
ln -sf /etc/nginx/sites-available/salescrm /etc/nginx/sites-enabled/salescrm
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx

step "9/9 Getting a free HTTPS certificate (Let's Encrypt) and scheduling backups"
if certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos -m "$EMAIL" --redirect; then
  sed -i "s|^DJANGO_HTTPS=.*|DJANGO_HTTPS=1|" "$ENVF"
  systemctl restart salescrm
  URL="https://$DOMAIN"
else
  echo "!! HTTPS certificate failed. Check that $DOMAIN points to this server's public IP, then run:"
  echo "   sudo certbot --nginx -d $DOMAIN --redirect && sudo sed -i 's/^DJANGO_HTTPS=.*/DJANGO_HTTPS=1/' $ENVF && sudo systemctl restart salescrm"
  URL="http://$DOMAIN"
fi
install -m 755 "$HERE/backup_db.sh" /usr/local/bin/salescrm-backup
echo "30 2 * * * root /usr/local/bin/salescrm-backup" > /etc/cron.d/salescrm-backup

echo
echo "Done. SalesCRM is running at $URL"
echo "Next: create the first Admin login:"
echo "  sudo -u salescrm bash -c 'set -a; . $ENVF; set +a; cd $APP/backend; $ROOT/venv/bin/python manage.py createsuperuser'"
