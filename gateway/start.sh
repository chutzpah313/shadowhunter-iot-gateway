#!/bin/bash
# Starts everything the demo needs on the gateway. Safe to run again.
cd "$(dirname "$0")" || exit 1
(cd mobius && docker compose up -d >/dev/null 2>&1) && echo "Mobius: started"
APPS="bridge live_dashboard sim_node"
if systemctl is-enabled -q bridge 2>/dev/null; then APPS="live_dashboard sim_node"; echo "bridge: $(systemctl is-active bridge) (its own user)"; fi      # after harden.sh
for p in $APPS; do
  pkill -u "$USER" -f "^python3 -u $p.py" && sleep 1
  setsid nohup python3 -u "$p.py" >> "$p.log" 2>&1 < /dev/null &
done
sleep 5
for p in $APPS; do
  pgrep -u "$USER" -f "^python3 -u $p.py" >/dev/null && echo "$p: running" || { echo "$p: FAILED"; tail -3 "$p.log"; }
done
for s in logshipper snap.mosquitto.mosquitto docker; do echo "$s: $(systemctl is-active $s)"; done
