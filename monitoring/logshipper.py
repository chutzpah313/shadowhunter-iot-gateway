#!/usr/bin/env python3
"""Ship security-relevant gateway log lines as JSON events over MQTT/TLS.

Lab 7 Part B, Group 9 SHADOWHUNTER (IIB20804).
Install to /opt/logshipper/ together with ca.crt, logshipper.crt, logshipper.key (Lab 3 PKI).
Events are published to secmon/<host>/events, QoS 1.
"""
import json
import re
import socket
import subprocess
import threading
import time

import paho.mqtt.client as mqtt

BROKER_HOST = "gw.grp9.lab"
BROKER_PORT = 8883
PKI = "/opt/logshipper"
HOST = socket.gethostname()

# (event type, regex). First match wins. Adjust a regex if your log format differs and
# note the change in the report (Lab 7 Part B tip).
RULES = [(t, re.compile(p)) for t, p in [
    ("mqtt_tls_fail",    r"OpenSSL Error|Client \S+ disconnected: protocol error|certificate verify failed"),
    ("mqtt_acl_deny",    r"Denied (?:PUBLISH|SUBSCRIBE) .*?from (?P<id>\S+)"),
    ("mqtt_connect",     r"New client connected from (?P<src>[\d.]+):\d+ as (?P<id>\S+)"),
    ("ssh_fail",         r"Failed \S+ for (?:invalid user )?(?P<id>\S+) from (?P<src>[\d.]+)"),
    ("ssh_invalid_user", r"Invalid user (?P<id>\S+) from (?P<src>[\d.]+)"),
    ("ssh_login",        r"Accepted \S+ for (?P<id>\S+) from (?P<src>[\d.]+)"),
    ("fw_block",         r"\[UFW BLOCK\].*SRC=(?P<src>[\d.]+).*DPT=(?P<port>\d+)"),
    ("f2b_ban",          r"Ban (?P<src>[\d.]+)"),
]]

# Works with paho-mqtt 2.x (pip) and 1.6 (Ubuntu 24.04 python3-paho-mqtt package).
if hasattr(mqtt, "CallbackAPIVersion"):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="logshipper")
else:
    client = mqtt.Client(client_id="logshipper")
client.tls_set(ca_certs=f"{PKI}/ca.crt",
               certfile=f"{PKI}/logshipper.crt",
               keyfile=f"{PKI}/logshipper.key")
client.connect(BROKER_HOST, BROKER_PORT)
client.loop_start()


def follow(cmd):
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
    for line in proc.stdout:
        for etype, rx in RULES:
            m = rx.search(line)
            if m:
                ev = {"ts": time.time(), "host": HOST, "type": etype,
                      **m.groupdict(), "raw": line.strip()[:300]}
                client.publish(f"secmon/{HOST}/events", json.dumps(ev), qos=1)
                break


SOURCES = (
    ["tail", "-n0", "-F", "/var/snap/mosquitto/common/mosquitto.log", "/var/log/fail2ban.log"],
    ["journalctl", "-f", "-n0", "-o", "cat"],   # sshd and kernel (ufw)
)

for cmd in SOURCES:
    threading.Thread(target=follow, args=(cmd,), daemon=True).start()

while True:
    time.sleep(60)
