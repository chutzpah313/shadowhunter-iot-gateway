#!/usr/bin/env python3
"""Second sensor node, sensor02b. SIMULATED: there is no second board. It has its own certificate."""
import base64
import json
import os
import random
import shutil
import time

import paho.mqtt.client as mqtt

from cse import PKI
from updater import STORE, apply_update, current

NAME = "sensor02b"
TOPIC = f"campus/{NAME}/config"               # signed settings arrive here, over mutual TLS
INBOX = os.path.join(STORE, "inbox")


def check_inbox():
    """Tries a waiting settings file once. Returns a note for the dashboard, or None."""
    if not os.path.isdir(INBOX):
        return None
    try:
        accepted, text = apply_update(INBOX)
    except (OSError, ValueError, KeyError, TypeError) as e:
        accepted, text = False, f"refused: unreadable file ({type(e).__name__})"
    shutil.rmtree(INBOX)
    with open(os.path.join(STORE, "last_result.part"), "w", encoding="utf-8") as f:
        json.dump({"accepted": accepted, "text": text}, f)
    os.replace(os.path.join(STORE, "last_result.part"), os.path.join(STORE, "last_result.json"))
    print(time.strftime("%H:%M:%S"), "settings", text, flush=True)
    return text


def on_connect(c, u, f, rc):
    if rc == 0:
        c.subscribe(TOPIC, 1)


def on_message(c, u, m):
    """Only puts the offer in the inbox. updater.py checks the signature and the version."""
    try:
        if len(m.payload) > 8192:
            raise ValueError
        offer = json.loads(m.payload)
        files = {name: base64.b64decode(offer[name], validate=True) for name in ("config.json", "config.sig")}
        shutil.rmtree(INBOX + ".part", ignore_errors=True)
        os.makedirs(INBOX + ".part")
        for name, data in files.items():
            with open(os.path.join(INBOX + ".part", name), "wb") as f:
                f.write(data)
        shutil.rmtree(INBOX, ignore_errors=True)
        os.replace(INBOX + ".part", INBOX)
    except (ValueError, KeyError, TypeError, OSError) as e:
        print(time.strftime("%H:%M:%S"), f"settings message dropped ({type(e).__name__})", flush=True)


if hasattr(mqtt, "CallbackAPIVersion"):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=NAME)
else:
    client = mqtt.Client(client_id=NAME)
client.tls_set(f"{PKI}/ca.crt", f"{PKI}/{NAME}.crt", f"{PKI}/{NAME}.key")
client.on_connect, client.on_message = on_connect, on_message
client.connect_async("gw.grp9.lab", 8883, 20)
client.loop_start()
temp, hum, seq = 26.5, 58.0, 0
os.makedirs(STORE, exist_ok=True)
config = current()
while True:
    time.sleep(config["interval_s"])
    note = check_inbox()
    config = current()
    if not client.is_connected():
        continue
    temp += (26.5 - temp) * 0.05 + random.gauss(0, 0.06)
    hum += (58 - hum) * 0.05 + random.gauss(0, 0.2)
    seq += 1
    reading = {"device": NAME, "temp": round(temp, 1), "humidity": round(hum, 1), "seq": seq,
               "source": "simulated", "config": config["version"], "ts": int(time.time())}
    if note:
        reading["update"] = note
    client.publish(f"campus/{NAME}/telemetry", json.dumps(reading), 1)
