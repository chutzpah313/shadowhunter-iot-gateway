#!/bin/bash
# Lab 3 Part D: certificate login against shared-key login, on a throwaway broker with throwaway keys.
# The real broker, certificates and firewall are not touched.
set -uo pipefail
T=$(mktemp -d); S=/snap/mosquitto/current; trap 'kill $B 2>/dev/null; rm -r "$T"' EXIT; cd "$T"
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.crt -subj /CN=throwaway -days 1 2>/dev/null
for n in localhost sensor03; do openssl req -new -newkey rsa:2048 -nodes -keyout $n.key -subj /CN=$n 2>/dev/null | openssl x509 -req -CA ca.crt -CAkey ca.key -CAcreateserial -days 1 -out $n.crt 2>/dev/null; done
KEY=$(openssl rand -hex 32); WRONG=$(openssl rand -hex 32); umask 077; echo "sensor03:$KEY" > psk
printf 'pattern write campus/%%u/telemetry\n' > acl
cat > m.conf <<E
listener 18993 127.0.0.1
cafile $T/ca.crt
certfile $T/localhost.crt
keyfile $T/localhost.key
require_certificate true
use_identity_as_username true
allow_anonymous false
acl_file $T/acl
listener 18994 127.0.0.1
psk_hint grp9-iot
psk_file $T/psk
use_identity_as_username true
allow_anonymous false
acl_file $T/acl
E
export L=$S/usr/lib:$S/usr/lib/x86_64-linux-gnu:$S/lib
LD_LIBRARY_PATH=$L $S/usr/sbin/mosquitto -c m.conf -v > log 2>&1 & B=$!; sleep 1.5
echo "Certificate and shared key compared, throwaway broker, $(date -u '+%F %T UTC')"
pub() { local e; if e=$(timeout 6 mosquitto_pub -h localhost -t campus/sensor03/telemetry -m ok -q 1 "${@:2}" 2>&1); then echo "$1: delivered"; else echo "$1: refused (${e%%$'\n'*})"; fi; }
pub "certificate, right      " -p 18993 --cafile ca.crt --cert sensor03.crt --key sensor03.key
pub "shared key, right       " -p 18994 --psk-identity sensor03 --psk $KEY
pub "shared key, wrong       " -p 18994 --psk-identity sensor03 --psk $WRONG
pub "shared key, unknown name" -p 18994 --psk-identity sensor99 --psk $KEY
size() { echo "$1: $(timeout 5 openssl s_client -connect localhost:"$2" "${@:3}" </dev/null 2>/dev/null | grep -E 'handshake has read|Cipher is' | tr '\n' ' ')"; }
echo; echo "Handshake size, seen from the device"
echo "(TLS 1.2 for both: this broker does not offer shared keys on TLS 1.3)"
for v in tls1_2; do
  size "$v certificate" 18993 -$v -CAfile ca.crt -cert sensor03.crt -key sensor03.key
  size "$v shared key " 18994 -$v -psk_identity sensor03 -psk $KEY
done
echo; echo "Broker log (keys are never logged)"; grep -iE 'psk|error|denied|connected|New client' log | grep -v 'Opening' | cut -c1-150 | head -14
