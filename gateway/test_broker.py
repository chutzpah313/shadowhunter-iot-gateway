#!/usr/bin/env python3
"""Labs 1 to 3 checks against the real broker: certificates, server name, topic rules.   python3 test_broker.py"""
import json
import os
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import warnings

import paho.mqtt.client as mqtt

warnings.filterwarnings("ignore")
PKI, GW = os.path.expanduser("~/pki"), "gw.grp9.lab"
tmp = tempfile.mkdtemp()
why = {}                             # the broker's TLS alert, when it hangs up after the handshake
threading.excepthook = lambda a: why.update(last=getattr(a.exc_value, "reason", None) or str(a.exc_value))
sh = lambda c: subprocess.run(c, shell=True, check=True, capture_output=True, cwd=tmp)
sh("openssl req -x509 -newkey rsa:2048 -nodes -keyout bad.key -out bad.crt -subj /CN=sensor01 -days 1")


def client(name, host=GW, ca=f"{PKI}/ca.crt", cert=None, key=None):
    """Returns (client, result) after trying to connect."""
    seen = {"rc": None, "sub": None, "got": [], "ack": None}
    c = mqtt.Client(client_id=f"check-{name}-{os.getpid()}", protocol=mqtt.MQTTv5)
    c.on_connect = lambda c, u, f, rc, p=None: seen.update(rc=str(rc))
    c.on_subscribe = lambda c, u, mid, rcs, p=None: seen.update(sub=str(rcs[0]))
    c.on_message = lambda c, u, m: seen["got"].append(m.topic)
    why.clear()
    try:
        c.tls_set(ca, cert or f"{PKI}/{name}.crt", key or f"{PKI}/{name}.key") if cert != "none" else c.tls_set(ca)
        c.connect(host, 8883, 10)
        c.loop_start()
        end = time.time() + 3
        while seen["rc"] is None and time.time() < end:
            time.sleep(0.05)
        time.sleep(0.4)
        return c, seen, "connected" if seen["rc"] == "Success" and c.is_connected() else f"refused by the broker ({why.get('last') or seen['rc']})"
    except (ssl.SSLError, OSError) as e:
        if "EOF" in str(e) or isinstance(e, ConnectionResetError):
            return c, seen, "refused by the broker (it closed the connection)"
        return c, seen, f"stopped: {getattr(e, 'verify_message', '') or getattr(e, 'reason', None) or e}"


rows = []


def row(name, want, got):
    ok = any(w in got for w in want.split("|"))
    rows.append(ok)
    print(f"{'ok   ' if ok else 'WRONG'} {name:<52}{got}", flush=True)


print("Broker checks", time.strftime("%Y-%m-%d %H:%M:%S %Z"))
c, _, r = client("bridge"); row("Right certificate, right CA, right name", "connected", r)
seen = _
c.subscribe("campus/+/telemetry", 0); time.sleep(6)
row("Bridge may read sensor topics", "message", f"{len(seen['got'])} messages" if seen["got"] else "nothing")
c.loop_stop(); c.disconnect()
_, _, r = client("bridge", ca=f"{tmp}/bad.crt"); row("Client trusts the wrong CA", "stopped", r)
_, _, r = client("bridge", host="127.0.1.1"); row("Server name not in the certificate (127.0.1.1)", "stopped", r)
c, _, r = client("x", cert="none"); row("No client certificate", "refused", r); c.loop_stop()
c, _, r = client("x", cert=f"{tmp}/bad.crt", key=f"{tmp}/bad.key"); row("Fake sensor01 certificate, not from our CA", "refused", r); c.loop_stop()
c, _, r = client("sensor02"); row("Revoked sensor02", "refused", r); c.loop_stop()

w, watch, r = client("dashboard"); w.subscribe("campus/+/telemetry", 0)
c, seen, r = client("sensor02b"); row("sensor02b connects", "connected", r)
c.subscribe("campus/sensor01/telemetry", 0); time.sleep(6)
row("sensor02b tries to read sensor01", "blocked", "blocked, no messages in 6 s" if not seen["got"] else "READ")
for who, cl in (("sensor02b", c), ("bridge", client("bridge")[0])):
    watch["got"].clear()
    topic = "campus/" + ("sensor02" if who == "sensor02b" else "sensor01") + "/telemetry"
    mark = time.time()
    cl.publish(topic, json.dumps({"check": who}), 1); time.sleep(1.5)
    with urllib.request.urlopen("http://127.0.0.1:8090/api/state", timeout=5) as r:      # the dashboard repeats the broker's log
        denied = [x["text"] for x in json.load(r)["log"] if x["at"] >= mark and "Denied PUBLISH" in x["text"] and topic in x["text"]]
    row(f"{who} tries to write {topic}", "Denied", "Denied by the broker, seen in its log" if denied else "NO DENIAL IN THE LOG")
    cl.loop_stop()
for v, name in ((ssl.TLSVersion.TLSv1_1, "TLS 1.1"),):
    x = ssl.create_default_context(cafile=f"{PKI}/ca.crt"); x.set_ciphers("ALL:@SECLEVEL=0")
    x.minimum_version = ssl.TLSVersion.TLSv1; x.maximum_version = v; x.load_cert_chain(f"{PKI}/bridge.crt", f"{PKI}/bridge.key")
    import socket
    try:
        x.wrap_socket(socket.create_connection((GW, 8883), 5), server_hostname=GW); got = "ACCEPTED"
    except OSError as e:
        got = f"refused ({getattr(e, 'reason', e)})"
    row(f"Old {name} connection", "refused", got)
print(f"{sum(rows)} of {len(rows)} checks passed")
sys.exit(not all(rows))
