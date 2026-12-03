#!/usr/bin/env bash
# Daily PostgreSQL backup for SalesCRM; keeps the last 14. setup_server.sh schedules it at 02:30 every night.
# Restore a backup:  gunzip -c /srv/salescrm/backups/<file>.sql.gz | sudo -u postgres psql salescrm
set -euo pipefail
DIR=/srv/salescrm/backups
mkdir -p "$DIR"
sudo -u postgres pg_dump salescrm | gzip > "$DIR/salescrm-$(date +%Y%m%d-%H%M).sql.gz"
ls -1t "$DIR"/salescrm-*.sql.gz | tail -n +15 | xargs -r rm --
