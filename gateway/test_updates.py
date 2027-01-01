#!/usr/bin/env python3
"""Signed settings for the SIMULATED sensor sensor02b, sent over MQTT with mutual TLS (port 8883).
Offers six files, restarts the node, and offers the accepted one again.   python3 test_updates.py"""
import base64
import json
import os
import subprocess
import sys
import time

import paho.mqtt.client as mqtt

from cse import PKI
from updater import HERE, STORE, current

TOPIC, RESULT = "campus/sensor02b/config", os.path.join(STORE, "last_result.json")
good = total = 0


def connect(who):
    old = {} if not hasattr(mqtt, "CallbackAPIVersion") else {"callback_api_version": mqtt.CallbackAPIVersion.VERSION1}
    c = mqtt.Client(client_id=f"settings-{who}", **old)
    c.tls_set(f"{PKI}/ca.crt", f"{PKI}/{who}.crt", f"{PKI}/{who}.key")
    c.connect("gw.grp9.lab", 8883, 20)
    c.loop_start()
    return c


def offer(client, name, wait=15):
    """Sends one prepared offer. Returns the node's own answer."""
    if os.path.exists(RESULT):
        os.remove(RESULT)
    folder = os.path.join(HERE, "config_updates", name)
    body = {f: base64.b64encode(open(os.path.join(folder, f), "rb").read()).decode() for f in ("config.json", "config.sig")}
    client.publish(TOPIC, json.dumps(body), 1).wait_for_publish()
    end = time.time() + wait
    while not os.path.exists(RESULT) and time.time() < end:
        time.sleep(0.2)
    return json.load(open(RESULT)) if os.path.exists(RESULT) else {"accepted": None, "text": "no answer from the node"}


def row(name, r, accept, word):
    global good, total
    ok = r["accepted"] is accept and word in r["text"]
    good, total = good + ok, total + 1
    print(f"{'ok   ' if ok else 'WRONG'} {time.strftime('%H:%M:%S')} {name:<44} {r['text']}", flush=True)


def restart_node():
    subprocess.run(["pkill", "-u", os.environ["USER"], "-f", "^python3 -u sim_node.py"])
    time.sleep(1)
    with open(os.path.join(HERE, "sim_node.log"), "a") as log:
        subprocess.Popen(["python3", "-u", "sim_node.py"], cwd=HERE, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                         start_new_session=True)
    time.sleep(4)


print("Signed settings over MQTT with mutual TLS, simulated sensor sensor02b", time.strftime("%Y-%m-%d %H:%M:%S %Z"))
print("before:", json.dumps(current()))
admin, stranger = connect("admin"), connect("dashboard")
time.sleep(1)
row("valid file sent by the dashboard app", offer(stranger, "valid", 8), None, "no answer")      # the broker drops it
row("signed with an attacker's key", offer(admin, "fake"), False, "signature")
row("genuine file changed after signing", offer(admin, "changed"), False, "signature")
row("genuine new version", offer(admin, "valid"), True, "applied")
row("genuine but old version", offer(admin, "old"), False, "rollback")
row("same version again", offer(admin, "valid"), False, "rollback")
kept = current()
restart_node()
print(f"      {time.strftime('%H:%M:%S')} node restarted, settings on disk: {json.dumps(current())}")
row("old version after the restart", offer(admin, "old"), False, "rollback")
row("same version after the restart", offer(admin, "valid"), False, "rollback")
print("after: ", json.dumps(current()))
print(f"{good} of {total} as expected")
sys.exit(good != total or current() != kept)
