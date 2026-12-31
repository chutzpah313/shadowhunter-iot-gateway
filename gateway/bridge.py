#!/usr/bin/env python3
"""Copies trusted sensor readings from the broker into Mobius.

Uses the 'bridge' certificate on both sides. Impossible or incomplete readings are not stored, and at most
one reading a second per device is stored, so a flood cannot fill the platform.
"""
import json
import queue
import time

import paho.mqtt.client as mqtt

from cse import PKI, request
from readings import problem

DEVICES = {"sensor01", "sensor02b"}          # devices that have a container in Mobius
jobs = queue.Queue(maxsize=100)
last = {}
refused = {}


def say(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


def on_connect(c, u, f, rc):
    say(f"broker connection: {'ok' if rc == 0 else rc}")
    c.subscribe("campus/+/telemetry", 1)


def on_message(c, u, m):
    device = m.topic.split("/")[1]
    try:
        r = json.loads(m.payload)
    except ValueError:
        r = None
    if device not in DEVICES:
        return
    why = problem(r)
    if why != refused.get(device):
        refused[device] = why
        say(f"{device}: {'not stored, ' + why if why else 'complete readings'}")
    if why:
        return
    if time.time() - last.get(device, 0) < 1 or jobs.full():
        return
    last[device] = time.time()
    jobs.put((device, {k: r[k] for k in ("temp", "humidity", "temp2", "humidity2", "seq", "source", "ts") if k in r}))


if hasattr(mqtt, "CallbackAPIVersion"):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id="bridge")
else:
    client = mqtt.Client(client_id="bridge")
client.tls_set(f"{PKI}/ca.crt", f"{PKI}/bridge.crt", f"{PKI}/bridge.key")
client.on_connect, client.on_message = on_connect, on_message
client.connect_async("gw.grp9.lab", 8883, 20)
client.loop_start()
state = None
while True:
    device, reading = jobs.get()
    try:
        status, rsc, _ = request("bridge", "Cbridge", "POST", f"/Mobius/{device}/telemetry",
                                 {"m2m:cin": {"con": reading}}, 4)
        now = "storing readings" if rsc == "2001" else f"refused {status}/{rsc}"
    except OSError as e:
        now = f"Mobius not reachable: {e}"
    if now != state:
        say(now)
        state = now
