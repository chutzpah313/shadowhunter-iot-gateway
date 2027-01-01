#!/bin/bash
# Lab 4: measures this gateway, hardens it, then measures it again. Needs the VM password.
#   ./harden.sh          ./harden.sh undo     (undo: firewall off, old SSH settings, bridge as before)
# Run it from the laptop over SSH. The laptop's address becomes the only admin address.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; OUT="$HERE/evidence_lab4"; PKI="$HOME/pki"; ME="$USER"
SSHD=/etc/ssh/sshd_config.d/10-hardening.conf; GW=192.0.2.10; NIC=ens33
ADMIN="${SSH_CONNECTION%% *}"
say() { echo; echo "[$(date +%H:%M:%S)] $*"; }
stop() { echo "PROBLEM: $*"; exit 1; }
sudo -v
if [ "${1:-}" = undo ]; then
  sudo ufw disable
  sudo iptables -F DOCKER-USER; sudo iptables -A DOCKER-USER -j RETURN
  sudo rm -f "$SSHD"; sudo sshd -t && sudo systemctl reload ssh
  sudo systemctl disable --now bridge 2>/dev/null || true
  sudo systemctl enable --now ModemManager 2>/dev/null || true
  "$HERE/start.sh"; echo "Undone."; exit 0
fi
[[ "$ADMIN" =~ ^192\.168\.83\.[0-9]+$ ]] || stop "connect with SSH from the laptop first, then run this again"
[ -s "$HOME/.ssh/authorized_keys" ] || stop "no SSH key is installed, so turning passwords off would lock you out"
mkdir -p "$OUT"
[ -e "$OUT/ports_after.txt" ] && stop "already hardened. To run it again: ./harden.sh undo, then move $OUT away"

measure() {        # $1 = before or after
  sudo ss -tulpn > "$OUT/ports_$1.txt"
  { grep -E '(bash|/sh)$' /etc/passwd; echo; echo "sudo group: $(getent group sudo)"; echo "docker group: $(getent group docker)"; } > "$OUT/accounts_$1.txt"
  sudo sshd -T | grep -E '^(permitrootlogin|maxauthtries|x11forwarding|passwordauthentication|kbdinteractiveauthentication|logingracetime|allowgroups) ' > "$OUT/ssh_$1.txt"
  sudo ufw status verbose > "$OUT/firewall_$1.txt"
  sudo fail2ban-client status sshd > "$OUT/fail2ban_$1.txt"
  systemctl list-units --type=service --state=running --no-legend --plain | awk '{print $1}' > "$OUT/services_$1.txt"
  if [ -x "$HOME/lynis/lynis" ]; then
    echo "Lynis is scanning, about a minute..."
    # Lynis wants its files owned by root, so it runs from a root-owned copy
    sudo rm -rf /opt/lynis; sudo cp -r "$HOME/lynis" /opt/lynis; sudo chown -R root:root /opt/lynis
    (cd /opt/lynis && sudo ./lynis audit system --quick --no-colors) > "$OUT/lynis_$1.txt" 2>&1 || true
    grep -m1 'Hardening index' "$OUT/lynis_$1.txt" || echo "Lynis gave no score, see lynis_$1.txt"
  fi
}

trap 'echo; echo "PROBLEM at line $LINENO. The firewall is switched off again. Send this text to Claude."; sudo ufw disable || true' ERR
say "1. Measuring before"
[ -e "$OUT/before_done" ] || measure before      # a second run after a problem keeps the first measurements
touch "$OUT/before_done"
sudo timeout 20 tcpdump -i any -s 0 -w /tmp/lab3_tls.pcap 'tcp port 8883' 2>/dev/null || true
sudo install -m 600 -o "$ME" /tmp/lab3_tls.pcap "$OUT/lab3_tls.pcap"; sudo rm -f /tmp/lab3_tls.pcap

say "2. SSH: keys only, no root, 3 tries"
printf '%s\n' 'PasswordAuthentication no' 'KbdInteractiveAuthentication no' 'PermitRootLogin no' 'MaxAuthTries 3' \
  'LoginGraceTime 30' 'AllowGroups sudo' 'X11Forwarding no' | sudo tee "$SSHD" >/dev/null
sudo sshd -t || { sudo rm "$SSHD"; stop "SSH settings refused, not applied"; }
sudo systemctl reload ssh
cp "$SSHD" "$OUT/ssh_10-hardening.conf"

say "3. Firewall: everything closed, admin laptop only ($ADMIN)"
sudo ufw --force reset >/dev/null
sudo ufw default deny incoming >/dev/null; sudo ufw default allow outgoing >/dev/null; sudo ufw default allow routed >/dev/null
sudo ufw allow from "$ADMIN" to any port 22 proto tcp comment 'SSH, admin laptop' >/dev/null
sudo ufw allow from "$ADMIN" to any port 8090 proto tcp comment 'Dashboard, admin laptop' >/dev/null
sudo ufw allow from "$ADMIN" to any port 8883 proto tcp comment 'MQTT over TLS, boards come through the laptop' >/dev/null
sudo ufw allow from 172.16.0.0/12 to any port 1880,8090,8883 proto tcp comment 'Node-RED and Mobius containers' >/dev/null
for i in cni0 flannel.1; do sudo ufw allow in on $i comment 'MicroK8s internal' >/dev/null; done
# Docker publishes 1880, 3000 and 8443 past ufw, so those three are filtered in Docker's own chain
sudo tee -a /etc/ufw/after.rules >/dev/null <<RULES

# SHADOWHUNTER: published containers only for the admin laptop
*filter
:DOCKER-USER - [0:0]
-A DOCKER-USER -i $NIC -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN
-A DOCKER-USER -i $NIC -s $ADMIN -j RETURN
-A DOCKER-USER -i $NIC -m limit --limit 10/min -j LOG --log-prefix "[UFW BLOCK] docker "
-A DOCKER-USER -i $NIC -j DROP
-A DOCKER-USER -j RETURN
COMMIT
RULES
sudo ufw logging on >/dev/null
sudo ufw --force enable
sudo iptables -S DOCKER-USER > "$OUT/docker_firewall.txt"

say "4. Bridge as its own user without a login"
id bridge >/dev/null 2>&1 || sudo useradd --system --home /opt/bridge --shell /usr/sbin/nologin bridge
sudo mkdir -p /opt/bridge/pki
sudo install -m 644 "$HERE/bridge.py" "$HERE/cse.py" "$HERE/readings.py" /opt/bridge/
sudo install -m 644 "$PKI/ca.crt" "$PKI/bridge.crt" /opt/bridge/pki/
sudo install -m 600 -o bridge -g bridge "$PKI/bridge.key" /opt/bridge/pki/
sudo tee /etc/systemd/system/bridge.service >/dev/null <<'UNIT'
[Unit]
Description=SHADOWHUNTER bridge, broker to Mobius
After=network-online.target snap.mosquitto.mosquitto.service docker.service
[Service]
User=bridge
Group=bridge
Environment=HOME=/opt/bridge PYTHONDONTWRITEBYTECODE=1
WorkingDirectory=/opt/bridge
ExecStart=/usr/bin/python3 -u /opt/bridge/bridge.py
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
[Install]
WantedBy=multi-user.target
UNIT
pkill -u "$ME" -f '^python3 -u bridge.py' || true
sudo systemctl daemon-reload; sudo systemctl enable --now bridge 2>/dev/null
cp /etc/systemd/system/bridge.service "$OUT/"

say "5. Auditor account: reads logs, no sudo, no password set"
id auditor >/dev/null 2>&1 || sudo adduser --disabled-password --gecos 'SHADOWHUNTER auditor' auditor >/dev/null
sudo usermod -aG adm,systemd-journal auditor

say "6. Services not needed"
sudo systemctl disable --now ModemManager 2>/dev/null || true
echo "ModemManager: disabled. It manages mobile modems and this gateway has none." > "$OUT/services_disabled.txt"
dpkg-query -W -f='${Package} ${Version}\n' > "$OUT/sbom_gateway.txt"
python3 -m pip freeze > "$OUT/sbom_python.txt" 2>/dev/null || true
snap list > "$OUT/sbom_snaps.txt"; docker images --digests > "$OUT/sbom_containers.txt"
timedatectl > "$OUT/time.txt"

say "7. Checks"
sleep 8
ok=0; bad=0
check() { if [ "$2" = yes ]; then echo "ok     $1"; ok=$((ok+1)); else echo "WRONG  $1"; bad=$((bad+1)); fi | tee -a "$OUT/checks.txt"; [ "$2" = yes ] || FAILED=1; }
yes() { "$@" >/dev/null 2>&1 && echo yes || echo no; }
FAILED=0; : > "$OUT/checks.txt"
check "firewall is on, default deny" "$(grep -q 'deny (incoming)' <<<"$(sudo ufw status verbose)" && echo yes || echo no)"
check "broker answers on 8883" "$(yes timeout 3 bash -c "</dev/tcp/$GW/8883")"
check "bridge runs as user bridge: $(ps -o user= -o cmd= -C python3 | grep bridge.py | tr -s ' ')" "$(grep -q '^bridge .*bridge.py' <<<"$(ps -o user= -o cmd= -C python3)" && echo yes || echo no)"
check "bridge stores readings in Mobius" "$(grep -q 'storing readings' <<<"$(sudo journalctl -u bridge -n 20 --no-pager)" && echo yes || echo no)"
P="$(ssh -o PubkeyAuthentication=no -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o BatchMode=yes "$ME@127.0.0.1" true 2>&1 | tail -1 || true)"
check "SSH with a password is refused: $P" "$(grep -q 'Permission denied (publickey)' <<<"$P" && echo yes || echo no)"
A="$(sudo -u auditor sudo -n -l 2>&1 | tail -1 || true)"
check "auditor cannot use sudo: $A" "$(sudo -u auditor sudo -n -l >/dev/null 2>&1 && echo no || echo yes)"
check "auditor can read logs" "$(sudo -u auditor journalctl -u ssh -n 1 --no-pager 2>/dev/null | grep -q . && echo yes || echo no)"
check "auditor cannot read the bridge's key" "$(sudo -u auditor cat /opt/bridge/pki/bridge.key >/dev/null 2>&1 && echo no || echo yes)"
check "fail2ban watches SSH" "$(yes sudo fail2ban-client status sshd)"

say "8. Measuring after"
measure after
sudo chown -R "$ME:$ME" "$OUT"
echo
if [ $FAILED = 0 ]; then echo "HARDENED. All checks passed. To put it back: ./harden.sh undo"
else echo "HARDENED, but a check failed (marked WRONG above)."; fi
