#!/bin/bash
# Last parts that need your password. Run on the gateway:  ~/shadowhunter/finish.sh
#   1. sensor02b may read its own settings topic, and nothing else changes in the broker's rules
#   2. log files are emptied daily and copies older than 30 days are deleted
#   3. old Mobius readings and Mobius access logs are deleted after 30 days, checked every hour
# Undo:  ~/shadowhunter/finish.sh undo
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ACL=/var/snap/mosquitto/common/acl; OUT="$HERE/evidence_finish"
LOGS="/var/snap/mosquitto/common/mosquitto.log /var/log/nginx/onem2m.json /var/log/nginx/error.log"
RULE="topic read campus/sensor02b/config"
sudo -v
reload() { sudo pkill -HUP -x mosquitto; sleep 1; }          # reads the rules again, clients stay connected
if [ "${1:-}" = undo ]; then
  sudo sed -i "\|^$RULE\$|d" "$ACL"; reload
  sudo rm -f /etc/logrotate.d/shadowhunter /etc/cron.d/shadowhunter
  echo "Undone"; exit
fi
mkdir -p "$OUT"
sudo cp "$ACL" "$OUT/acl_before.txt"
sudo grep -qxF "$RULE" "$ACL" || sudo sed -i "\|^topic write campus/sensor02b/telemetry\$|a $RULE" "$ACL"
sudo grep -qxF "$RULE" "$ACL"
reload
sudo cat "$ACL" > "$OUT/acl_after.txt"

sudo tee /etc/logrotate.d/shadowhunter >/dev/null <<R
$LOGS {
    su root root
    daily
    rotate 30
    maxage 30
    dateext
    compress
    copytruncate
    missingok
    notifempty
}
R
sudo chmod 644 /etc/logrotate.d/shadowhunter
sudo logrotate -d /etc/logrotate.d/shadowhunter > "$OUT/logrotate_check.txt" 2>&1
grep -qi "^error" "$OUT/logrotate_check.txt" && { echo "PROBLEM in the log rule"; sudo rm /etc/logrotate.d/shadowhunter; exit 1; }

sudo tee /etc/cron.d/shadowhunter >/dev/null <<R
# Personal data retention: 30 days
17 * * * * labadmin cd $HERE && python3 retention.py > retention.log 2>&1; find $HERE/mobius/src/log -name 'access-*.log' -mtime +30 -delete
R
sudo chmod 644 /etc/cron.d/shadowhunter
cat /etc/logrotate.d/shadowhunter /etc/cron.d/shadowhunter > "$OUT/retention_rules.txt"

# proof that the log rule deletes old copies: same options, on made-up files in a separate folder
T=$(mktemp -d); trap 'sudo rm -rf "$T"' EXIT
sed "1s|.*|$T/test.log {|" /etc/logrotate.d/shadowhunter | grep -v "su root" > "$T/rule"
echo "new line" > "$T/test.log"
for d in 40 31 29 1; do n="$T/test.log-$(date -d "-$d day" +%Y%m%d).gz"; echo old | gzip > "$n"; touch -d "-$d day" "$n"; done
{ echo "Log retention test, made-up log files, same rule as the real logs. $(date -u '+%F %T UTC')"
  echo "before:"; (cd "$T"; ls test.log*)
  /usr/sbin/logrotate -f -s "$T/state" "$T/rule"
  echo "after:"; (cd "$T"; ls test.log*); } > "$OUT/log_retention_test.txt" 2>&1
sudo chown -R "$USER": "$OUT"
cat "$OUT/log_retention_test.txt"; echo; diff "$OUT/acl_before.txt" "$OUT/acl_after.txt" || true
echo "DONE"
