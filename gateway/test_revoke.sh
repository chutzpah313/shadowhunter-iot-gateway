#!/bin/bash
# Tests revoke_demo.sh from start to end with a throwaway CA and a throwaway broker on port 18990.
# It never touches the real certificates, the real broker or Mobius.
set -uo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"; T=$(mktemp -d); BIN=/snap/mosquitto/current/usr/sbin/mosquitto
trap 'kill $(cat $T/pid 2>/dev/null) 2>/dev/null; pkill -u "$USER" -f "^python3 -u node_test_$$.py"; rm -r "$T"' EXIT
mkdir -p $T/pki $T/certs $T/fake $T/app/mobius/pki; cp ~/pki/ca.cnf $T/pki/; cp $SRC/client.ext $SRC/revoke_demo.sh $T/app/
echo 'import time; time.sleep(120)' > $T/app/node_test_$$.py
cd $T/pki; touch index.txt; echo 1000 > crlnumber; echo A0000001 > ca.srl
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.crt -subj /CN=throwaway -days 2 2>/dev/null
for n in server sensor02b; do cn=$n; [ $n = server ] && cn=gw.grp9.lab
  openssl req -new -newkey rsa:2048 -nodes -keyout $n.key -subj /CN=$cn 2>/dev/null | openssl x509 -req -CA ca.crt -CAkey ca.key -CAserial ca.srl -days 2 -out $n.crt 2>/dev/null; done
openssl ca -config ca.cnf -gencrl -out crl.pem 2>/dev/null; cp crl.pem ca.crt server.crt server.key $T/certs/
cat > $T/m.conf <<E
listener 18990
cafile $T/certs/ca.crt
certfile $T/certs/server.crt
keyfile $T/certs/server.key
crlfile $T/certs/crl.pem
require_certificate true
use_identity_as_username true
E
cat > $T/broker.sh <<E
kill \$(cat $T/pid 2>/dev/null) 2>/dev/null; sleep 0.5
LD_LIBRARY_PATH=/snap/mosquitto/current/usr/lib:/snap/mosquitto/current/usr/lib/x86_64-linux-gnu:/snap/mosquitto/current/lib setsid $BIN -c $T/m.conf > $T/m.log 2>&1 < /dev/null & echo \$! > $T/pid
E
printf '#!/bin/bash\ncase "$1" in -v) ;; install) shift; install "$@";; systemctl) bash %s/broker.sh;; esac\n' $T > $T/fake/sudo
printf '#!/bin/bash\nexit 0\n' > $T/fake/docker; chmod +x $T/fake/*
bash $T/broker.sh; sleep 1.5
run() { PATH=$T/fake:$PATH PKI=$T/pki CERTS=$T/certs PORT=18990 NODE=node_test_$$.py bash $T/app/revoke_demo.sh; }
bad=0; check() { echo "   $1: $2"; [ "$2" = ok ] || bad=1; }
echo "1. Full run"; printf '\n\n' | run; check "full run" "$([ $? = 0 ] && echo ok || echo WRONG)"
check "node restarted" "$(pgrep -f "^python3 -u node_test_$$.py" >/dev/null && echo ok || echo WRONG)"
echo; echo "2. Stopped after the revoke, then run again"; printf '\n' | run; check "stopped half way" "$([ $? != 0 ] && echo ok || echo WRONG)"
printf '\n' | run; check "second run recovers" "$([ $? = 0 ] && echo ok || echo WRONG)"
echo; echo "3. Certificate file missing"; rm sensor02b.crt; printf '\n' | run; check "missing file recovers" "$([ $? = 0 ] && echo ok || echo WRONG)"
echo; echo "4. Full run once more"; printf '\n\n' | run; check "runs again" "$([ $? = 0 ] && echo ok || echo WRONG)"
check "no leftovers" "$(ls | grep -qE 'stolen|new' && echo WRONG || echo ok)"
echo; [ $bad = 0 ] && echo "ALL OK" || { echo "FAILED"; tail -5 $T/m.log; }
