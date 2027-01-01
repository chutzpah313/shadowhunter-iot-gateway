#!/usr/bin/env python3
"""Seven real attacks on our own gateway, with start time, alert time and time to detect.   python3 attack_times.py
The device attacks use the certificate of sensor02b, the SIMULATED sensor. The ESP32 takes no part."""
import json
import time
import urllib.request

import paho.mqtt.client as mqtt

from cse import PKI

URL = "http://127.0.0.1:8090"
stamp = lambda t: time.strftime("%H:%M:%S", time.gmtime(t)) + f".{int(t * 10) % 10}"
state = lambda: json.load(urllib.request.urlopen(URL + "/api/state", timeout=5))


def button(name):
    urllib.request.urlopen(urllib.request.Request(f"{URL}/api/attack/{name}", b"", {"X-Shadowhunter": "1"}), timeout=30).read()


def as_sensor02b(messages, topic="campus/sensor02b/telemetry", temp=26.5, gap=0.0):
    c = mqtt.Client(client_id="attack-test", protocol=mqtt.MQTTv311)
    c.tls_set(f"{PKI}/ca.crt", f"{PKI}/sensor02b.crt", f"{PKI}/sensor02b.key")
    c.connect("gw.grp9.lab", 8883, 20)
    c.loop_start()
    time.sleep(0.5)
    began = time.time()
    for i in range(messages):
        c.publish(topic, json.dumps({"device": "sensor02b", "temp": temp, "humidity": 58.0, "seq": 900000 + i,
                                     "source": "simulated", "ts": int(time.time())}), 1)
        time.sleep(gap)
    time.sleep(0.5)
    c.loop_stop()
    c.disconnect()
    return began


ATTACKS = [
    ("Client without a certificate", "no-certificate", lambda: button("unknown")),
    ("Revoked certificate, sensor02", "revoked-certificate", lambda: button("revoked")),
    ("sensor02b writes to sensor01's topic", "topic-violation", lambda: as_sensor02b(1, "campus/sensor01/telemetry")),
    ("Impossible value, 99.9 °C from sensor02b", "impossible-value", lambda: as_sensor02b(1, temp=99.9)),
    ("Flood, 30 messages from sensor02b", "message-flood", lambda: as_sensor02b(30, gap=0.05)),
    ("Dashboard app pretends to be the bridge", "fake-app-identity", lambda: button("identity")),
    ("Access rule changed in Mobius", "access-rules-changed", lambda: button("rules")),
]
print("Attacks on our own gateway", time.strftime("%Y-%m-%d", time.gmtime()), "times in UTC. sensor02b is a simulated sensor")
print(f"{'attack':<44}{'rule':<24}{'start':<12}{'alert':<12}{'time to detect'}")
bad = 0
for name, rule, run in ATTACKS:
    start = time.time()
    start = run() or start
    seen, end = None, time.time() + 20
    while seen is None and time.time() < end:
        seen = min((a["at"] if a["at"] >= start else a["last"] for a in state()["alerts"] if a["rule"] == rule and a["last"] >= start), default=None)
        time.sleep(0.1)
    bad += seen is None
    print(f"{name:<44}{rule:<24}{stamp(start):<12}" + (f"{stamp(seen):<12}{seen - start:.1f} s" if seen else "NO ALERT IN 20 s"), flush=True)
    time.sleep(2)
print(f"{len(ATTACKS) - bad} of {len(ATTACKS)} detected, limit 60 s")
