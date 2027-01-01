#!/bin/bash
# Live demo: sensor02b (simulated) is stolen, gets revoked, then comes back with a new key.
# sensor01, the real board, keeps working. Run on the gateway:  shadowhunter/revoke_demo.sh
# It changes the real revocation list, so the old sensor02b certificate can never be used again.
# If it stops half way, run it again. It carries on from where it was.
set -euo pipefail
umask 077
HERE="$(cd "$(dirname "$0")" && pwd)"; D=sensor02b
# test_revoke.sh changes these to work on a separate copy
PKI="${PKI:-$HOME/pki}"; CERTS="${CERTS:-/var/snap/mosquitto/common/certs}"; PORT="${PORT:-8883}"; NODE="${NODE:-sim_node.py}"
C="$PKI/$D"; STOLEN="$PKI/stolen"
say() { echo; echo "[$(date +%H:%M:%S)] $*"; }
fail() { echo "PROBLEM: $*"; exit 1; }
serial() { openssl x509 -in "$1.crt" -noout -serial 2>/dev/null | cut -d= -f2; }
revoked() { grep -q "^R.*[[:space:]]$1[[:space:]]" "$PKI/index.txt"; }
matches() { [ -s "$1.crt" ] && [ -s "$1.key" ] && [ "$(openssl x509 -in "$1.crt" -noout -pubkey 2>/dev/null)" = "$(openssl pkey -in "$1.key" -pubout 2>/dev/null)" ]; }
reachable() { timeout 3 bash -c "</dev/tcp/gw.grp9.lab/$PORT" 2>/dev/null; }
wait_broker() { for _ in $(seq 20); do reachable && return 0; sleep 0.5; done; fail "the broker did not come back"; }
accepted() { reachable || fail "the broker is not running"
             timeout 6 openssl s_client -connect "gw.grp9.lab:$PORT" -tls1_2 -CAfile "$PKI/ca.crt" -cert "$1.crt" -key "$1.key" \
               -verify_return_error </dev/null >/dev/null 2>&1; }
ca() { (cd "$PKI" && openssl ca -config ca.cnf "$@"); }
publish_list() {      # give the current revocation list to the broker and to Mobius
  ca -gencrl -out crl.pem 2>/dev/null
  sudo install -m 644 "$PKI/crl.pem" "$CERTS/crl.pem"
  sudo systemctl restart snap.mosquitto.mosquitto
  cp "$PKI/crl.pem" "$HERE/mobius/pki/crl.pem"
  docker exec shadowhunter-cse-nginx-1 nginx -s reload 2>/dev/null
  wait_broker
}
restart_node() {      # only this node, so the dashboard keeps its alerts
  pkill -u "$USER" -f "^python3 -u $NODE" || true
  sleep 1
  (cd "$HERE" && setsid nohup python3 -u "$NODE" >> "${NODE%.py}.log" 2>&1 < /dev/null &)
}

sudo -v
trap 'rm -f "$STOLEN.crt" "$STOLEN.key" "$C.crt.new" "$C.key.new"' EXIT
OLD=$(serial "$C" || true)
if matches "$C" && ! revoked "$OLD"; then
  cp "$C.crt" "$STOLEN.crt"; cp "$C.key" "$STOLEN.key"        # the thief's copy
  accepted "$STOLEN" || fail "$D is refused already, although its certificate is not revoked"
  say "$D is active. Certificate ends in ${OLD: -4}"
  read -rp "Press Enter to revoke it "
  ca -revoke "$C.crt" 2>&1 | grep -i "updated"
  publish_list
  accepted "$STOLEN" && fail "the stolen certificate is still accepted"
  say "REVOKED. The broker now refuses the stolen certificate"
else
  say "$D has no working certificate. Carrying on with the recovery"
  if matches "$C"; then cp "$C.crt" "$STOLEN.crt"; cp "$C.key" "$STOLEN.key"; fi
  publish_list
fi

read -rp "Press Enter to give the device a new key "
openssl req -new -newkey rsa:2048 -nodes -keyout "$C.key.new" -subj "/CN=$D" 2>/dev/null |
  openssl x509 -req -CA "$PKI/ca.crt" -CAkey "$PKI/ca.key" -CAserial "$PKI/ca.srl" -days 90 -sha256 \
    -extfile "$HERE/client.ext" -out "$C.crt.new" 2>/dev/null
mv "$C.key.new" "$C.key"; mv "$C.crt.new" "$C.crt"
restart_node
accepted "$C" || fail "the new certificate is refused"
if [ -f "$STOLEN.crt" ] && accepted "$STOLEN"; then fail "the stolen certificate works again"; fi
NEW=$(serial "$C")
say "RECOVERED. $D is back with a new key. Certificate ends in ${NEW: -4}"
echo "The stolen certificate is still refused."
