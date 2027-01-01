#!/usr/bin/env bash
# Lab 7 Part E response drill: sensor02 is compromised. Run on the security officer machine,
# inside the Lab 3 PKI folder (ca.crt, ca.key, sensor02.crt). Records UTC timestamps for the incident log.
# Usage:  ./revoke_sensor02.sh  2>&1 | tee drill-$(date +%Y%m%d-%H%M).log
set -euo pipefail
cd "${PKI_DIR:-$HOME/pki}"
ts() { date -u +%Y-%m-%dT%H:%M:%SZ; }

echo "[$(ts)] CONTAIN 1/3 transport: revoke sensor02 certificate"
if [ ! -f ca.cnf ]; then
cat > ca.cnf <<'EOF'
[ ca ]
default_ca = grp_ca
[ grp_ca ]
dir              = .
database         = $dir/index.txt
crlnumber        = $dir/crlnumber
certificate      = $dir/ca.crt
private_key      = $dir/ca.key
default_crl_days = 30
default_md       = sha256
EOF
fi
[ -f index.txt ] || touch index.txt
[ -f crlnumber ] || echo 1000 > crlnumber
openssl x509 -in sensor02.crt -noout -subject -serial -enddate
openssl ca -config ca.cnf -revoke sensor02.crt
openssl ca -config ca.cnf -gencrl -out crl.pem
openssl crl -in crl.pem -noout -text | grep -A2 "Revoked Certificates"

cat <<'EOT'
Next, on the gateway (copy crl.pem first, e.g. scp crl.pem labadmin@gw.grp9.lab:/tmp/):
  sudo install -m 644 /tmp/crl.pem /etc/mosquitto/certs/crl.pem
  # under 'listener 8883' in mosquitto.conf:  crlfile /etc/mosquitto/certs/crl.pem
  sudo systemctl restart mosquitto
  # nginx (Lab 5):  ssl_crl /etc/nginx/certs/crl.pem;  then sudo nginx -t && sudo systemctl reload nginx

CONTAIN 2/3 service: remove sensor02 originator from its ACPs (Lab 5 acp-telemetry), delete its AE if needed.
CONTAIN 3/3 network:  sudo ufw insert 1 deny from <sensor02-ip>

VERIFY:
  sudo grep -i "revoked" /var/log/mosquitto/mosquitto.log | tail -3     # sensor02 rejected
  mosquitto_sub ... -t 'campus/sensor01/telemetry' -C 3                 # sensor01 still flowing

RECOVER: issue sensor02b
  openssl req -new -newkey rsa:2048 -nodes -keyout sensor02b.key -out sensor02b.csr -subj "/CN=sensor02b"
  openssl x509 -req -in sensor02b.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out sensor02b.crt -days 90 -sha256
  then add sensor02b to the MQTT ACL and the oneM2M ACP, start the replacement simulator and confirm data in Grafana.
EOT
echo "[$(ts)] script done. Record each later step's time in report/incident-log.md"
