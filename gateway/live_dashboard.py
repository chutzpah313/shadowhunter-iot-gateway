#!/usr/bin/env python3
"""SHADOWHUNTER live dashboard. Runs on the gateway VM.

Reads the real broker with the read-only 'dashboard' certificate, applies the detection
rules and serves one web page. It never makes up a reading: no data means "No data".

Run:   python3 live_dashboard.py
Open:  start.py on the laptop signs in with the SSH key and opens a tunnel. Direct visits are refused
"""
import argparse
import ipaddress
import json
import os
import re
import shutil
import ssl
import threading
import time
import warnings
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import health

warnings.filterwarnings("ignore", category=DeprecationWarning)

from readings import number, problem

HERE = os.path.dirname(os.path.abspath(__file__))
CSE_LOG = "/var/log/nginx/onem2m.json"
CSE_CONF = os.path.join(HERE, "mobius", "src", "conf.json")
ACP = "/Mobius/acp-telemetry"
STATIC = ("/three.min.js", "/OrbitControls.js", "/scene.js")     # the 3D view, so it works without internet
OFFLINE_AFTER = 20          # seconds without a message
RATE_WINDOW = 10            # seconds
RATE_LIMIT = 10             # messages per window. A healthy sensor sends 2
TEMP_RANGE = (-10, 60)
MISMATCH = 6                # °C between the two sensors, for two readings in a row
REPEAT_AFTER = 15           # one alert line per burst


class Monitor:
    """Detection rules and the state shown on the page."""

    def __init__(self, clock=time.time):
        self.clock = clock
        self.lock = threading.RLock()
        self.broker = False
        self.devices = {}
        self.alerts = deque(maxlen=100)
        self.log = deque(maxlen=200)
        self.delivered = self.blocked = 0
        self.last_block = {}
        self.stored, self.stored_at, self.restoring = 0, None, False
        self.next_id = 1

    def _id(self):
        self.next_id += 1
        return self.next_id

    def alert(self, rule, title, source, detail, blocked):
        now = self.clock()
        for a in self.alerts:
            if a["rule"] == rule and a["source"] == source and now - a["last"] < REPEAT_AFTER:
                a["count"] += 1
                a["last"] = now
                a["detail"] = detail
                return
        self.alerts.appendleft({"id": self._id(), "at": now, "last": now, "rule": rule, "title": title,
                                "source": source, "detail": detail, "blocked": blocked, "count": 1})

    def add_log(self, text, tone=""):
        self.log.appendleft({"id": self._id(), "at": self.clock(), "text": text[:220], "tone": tone})

    def telemetry(self, device, data):
        with self.lock:
            now = self.clock()
            d = self.devices.setdefault(device, {"points": deque(maxlen=400), "times": deque(maxlen=3000),
                                                 "rates": deque(maxlen=120), "online": False})
            if not d["online"]:
                self.add_log(f"{device} is online", "good")
            d.update(online=True, last=now, hardware=data.get("source") == "esp32", rssi=data.get("rssi"))
            d["times"].append(now)
            self.delivered += 1
            if number(data.get("fw")):
                d["fw"] = data["fw"]
            note = data.get("update")
            if isinstance(note, str) and note:
                d["update"], d["update_at"] = note[:60], now
                if note.startswith("refused"):
                    self.blocked += 1
                    self.alert("bad-update", "Bad update refused", device, f"The board {note[:60]}", True)
                self.add_log(f"{device} update: {note[:60]}", "warn" if note.startswith("refused") else "good")
            why = problem(data)
            if why != d.get("problem") and why != "impossible temperature":     # that one has its own alert
                d["problem"] = why
                self.add_log(f"{device}: {'not stored, ' + why if why else 'readings are complete'}", "warn" if why else "good")
            t, h = data.get("temp", data.get("temperature")), data.get("humidity", data.get("hum"))
            if number(t):
                bad = not TEMP_RANGE[0] <= t <= TEMP_RANGE[1]
                if bad:
                    self.alert("impossible-value", "Impossible reading", device,
                               f"{t} °C is outside {TEMP_RANGE[0]} to {TEMP_RANGE[1]} °C", False)
                    self.add_log(f"{device} sent {t} °C. Flagged as impossible", "bad")
                else:
                    d["temp"], d["humidity"] = t, h if number(h) else None
                # second sensor on the same board, only in normal readings
                t2, h2 = data.get("temp2"), data.get("humidity2")
                if number(t2):
                    d["temp2"], d["humidity2"], d["last2"] = t2, h2 if number(h2) else None, now
                    apart = abs(t - t2) > MISMATCH
                    d["apart"] = d.get("apart", 0) + 1 if apart else 0
                    if d["apart"] >= 2:
                        self.alert("sensor-mismatch", "Sensors disagree", device,
                                   f"{t} °C and {t2} °C. One may be heated, tampered with or faulty", False)
                # during a flood keep one point a second so the graph keeps its history
                if bad or not d["points"] or now - d["points"][-1][0] >= 1:
                    d["points"].append((now, t, h if number(h) else None, bad))
            rate = sum(now - x <= RATE_WINDOW for x in d["times"])
            if rate > RATE_LIMIT:
                self.alert("message-flood", "Message flood", device,
                           f"{rate} messages in {RATE_WINDOW} s. Normal is about 2", False)

    def security(self, ev):
        with self.lock:
            kind, raw, now = ev.get("type"), str(ev.get("raw", "")), self.clock()
            if kind == "mqtt_tls_fail":
                # the broker writes several log lines for one refused client
                if now - self.last_block.get("tls", 0) > 0.4:
                    self.blocked += 1
                    self.last_block["tls"] = now
                if "revoked" in raw.lower() or "certificate verify failed" in raw.lower():
                    self.alert("revoked-certificate", "Bad certificate refused", "gateway",
                               "The certificate is revoked or not from our CA", True)
                elif "did not return a certificate" in raw.lower():
                    self.alert("no-certificate", "Unknown client refused", "gateway",
                               "The client had no certificate", True)
                elif not any(a["last"] > now - 3 and a["blocked"] for a in self.alerts):
                    self.alert("tls-failure", "Secure login failed", "gateway",
                               "The broker refused a TLS connection", True)
                self.add_log(raw, "warn")
            elif kind == "mqtt_acl_deny":
                self.blocked += 1
                topic = re.search(r"'([^']+)'", raw)
                who = str(ev.get("id", "unknown"))
                self.alert("topic-violation", "Wrong topic blocked", who,
                           "Tried to use " + (topic.group(1) if topic else "a topic it does not own"), True)
                self.add_log(raw, "warn")
            elif kind in ("ssh_fail", "ssh_invalid_user"):
                self.alert("ssh-guessing", "SSH login failed", str(ev.get("src", "unknown")),
                           f"User {ev.get('id', '?')}", True)
                self.add_log(raw, "warn")
            elif kind == "mqtt_connect":
                self.add_log(raw, "")

    def platform(self, e):
        """One line of the Mobius front door log."""
        with self.lock:
            who, origin, status, rsc = e.get("cn") or "", e.get("origin") or "", e.get("status"), e.get("rsc") or ""
            text = f"Mobius {e.get('method')} {e.get('uri')} by {who or 'no certificate'} as {origin or 'nobody'}: {rsc or status}"
            if rsc == "2001" and "/telemetry" in str(e.get("uri")):
                self.stored += 1
                self.stored_at = self.clock()
                return
            if status == 400 and not rsc:
                self.alert("platform-no-certificate", "Mobius refused a client", who or "unknown",
                           "No valid client certificate", True)
            elif status == 403 and not rsc:
                self.alert("fake-app-identity", "Fake app identity blocked", who or "unknown",
                           f"Certificate says {who}, request says {origin}", True)
            elif rsc in ("4103", "4107"):
                self.alert("platform-denied", "Mobius denied a request", origin,
                           f"{e.get('method')} {e.get('uri')} is not allowed", True)
            else:
                return
            self.blocked += 1
            self.add_log(text, "warn")

    def rules_changed(self, sgn):
        with self.lock:
            if self.restoring:
                self.add_log("Mobius access rules restored", "good")
                return
            rep = (sgn.get("nev") or {}).get("rep") or {}
            acr = ((rep.get("m2m:acp") or {}).get("pv") or {}).get("acr") or []
            names = ", ".join(str(o) for r in acr for o in r.get("acor", []))
            self.alert("access-rules-changed", "Access rules changed", "Mobius",
                       f"Now allowed: {names}" if names else "The telemetry access rules were edited", False)
            self.add_log("Mobius reported a change to acp-telemetry", "bad")

    def tick(self):
        """Once a second: message rates and devices that went quiet."""
        with self.lock:
            now = self.clock()
            for name, d in self.devices.items():
                while d["times"] and now - d["times"][0] > RATE_WINDOW:
                    d["times"].popleft()
                d["rates"].append((now, len(d["times"])))
                if d["online"] and now - d["last"] > OFFLINE_AFTER:
                    d["online"] = False
                    self.alert("device-offline", "Device went silent", name,
                               f"No message for {OFFLINE_AFTER} s", False)
                    self.add_log(f"{name} went silent", "bad")

    def snapshot(self):
        with self.lock:
            now = self.clock()
            return {"now": now, "broker": self.broker, "delivered": self.delivered, "blocked": self.blocked,
                    "attack": any(now - a["last"] < 12 and a["rule"] != "device-offline" for a in self.alerts),
                    "stored": self.stored, "platform": self.stored_at is not None and now - self.stored_at < OFFLINE_AFTER,
                    "limit": RATE_LIMIT, "window": RATE_WINDOW,
                    "devices": {n: {"online": d["online"], "last": d["last"], "temp": d.get("temp"),
                                    "humidity": d.get("humidity"), "rssi": d["rssi"],
                                    "temp2": d.get("temp2") if now - d.get("last2", 0) <= OFFLINE_AFTER else None,
                                    "humidity2": d.get("humidity2") if now - d.get("last2", 0) <= OFFLINE_AFTER else None, "hardware": d["hardware"], "problem": d.get("problem"), "fw": d.get("fw"),
                                    "rate": len(d["times"]),
                                    "points": [p for p in d["points"] if now - p[0] <= 180],
                                    "rates": [r for r in d["rates"] if now - r[0] <= 120]}
                                for n, d in self.devices.items()},
                    "alerts": list(self.alerts)[:30], "log": list(self.log)[:60]}


# ------------------------------------------------------------------ broker connection

def make_client(args, client_id, cert):
    import paho.mqtt.client as mqtt
    if hasattr(mqtt, "CallbackAPIVersion"):
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=client_id)
    else:
        c = mqtt.Client(client_id=client_id)
    pki = os.path.expanduser(args.pki)
    files = {"certfile": f"{pki}/{cert}.crt", "keyfile": f"{pki}/{cert}.key"} if cert else {}
    c.tls_set(ca_certs=f"{pki}/ca.crt", **files)
    return c


def watch_broker(args, mon):
    def on_connect(c, u, f, rc):
        mon.broker = rc == 0
        if rc == 0:
            c.subscribe([("campus/+/telemetry", 1), ("secmon/+/events", 1)])
            mon.add_log("Dashboard connected to the broker over mutual TLS", "good")

    def on_disconnect(c, u, rc):
        mon.broker = False

    def on_message(c, u, m):
        try:
            data = json.loads(m.payload)
        except ValueError:
            return
        if not isinstance(data, dict):
            return
        if m.topic.startswith("secmon/"):
            mon.security(data)
        else:
            mon.telemetry(m.topic.split("/")[1], data)

    c = make_client(args, f"live-dashboard-{os.getpid()}", "dashboard")
    c.on_connect, c.on_disconnect, c.on_message = on_connect, on_disconnect, on_message
    c.reconnect_delay_set(1, 5)
    c.connect_async(args.broker, args.port, 20)
    c.loop_start()


def try_connect(args, client_id, cert):
    """A real connection attempt. Returns accepted, refused or error."""
    answer = []
    c = make_client(args, client_id, cert)
    c.on_connect = lambda cl, u, f, rc: answer.append(rc)
    try:
        c.connect(args.broker, args.port, 10)
    except ssl.SSLCertVerificationError as e:
        return f"error: {e.verify_message}"
    except (ssl.SSLError, ConnectionResetError):
        return "refused"
    except OSError as e:
        return f"error: {e}"
    end = time.time() + 4
    while time.time() < end and not answer:
        try:
            if c.loop(timeout=0.2) != 0:
                return "refused"
        except OSError:
            return "refused"
    if not answer:
        return "error: no answer"
    c.disconnect()
    return "accepted" if answer[0] == 0 else "refused"


def follow_platform_log(mon):
    """Follow the log like tail -F, starting at the end."""
    f, inode = None, None
    while True:
        try:
            if f is None or os.stat(CSE_LOG).st_ino != inode or os.stat(CSE_LOG).st_size < f.tell():    # new or emptied file
                first = inode is None
                f = open(CSE_LOG, encoding="utf-8")
                inode = os.fstat(f.fileno()).st_ino
                if first:
                    f.seek(0, os.SEEK_END)
            line = f.readline()
            if line:
                mon.platform(json.loads(line))
                continue
        except (OSError, ValueError):
            pass
        time.sleep(0.3)


def fake_identity():
    from cse import request
    results = []
    for _ in range(3):
        status, rsc, _d = request("dashboard", "Cbridge", "POST", "/Mobius/sensor01/telemetry",
                                  {"m2m:cin": {"con": {"temp": 25, "fake": True}}}, 4)
        results.append("refused" if status == 403 and not rsc else "accepted")
    return results


def change_rules(mon):
    """A stolen super-user name adds an intruder to the access rules. They are put back after 4 s."""
    from cse import request
    with open(CSE_CONF, encoding="utf-8") as f:
        root = json.load(f)["superUser"]
    _, _, data = request("admin", "CAdmin", "GET", ACP)
    good = data["m2m:acp"]["pv"]
    put = lambda pv: request("admin", root, "PUT", ACP, {"m2m:acp": {"pv": pv}})[1]
    try:
        changed = put({"acr": good["acr"] + [{"acor": ["Cintruder"], "acop": 63}]})
        time.sleep(4)
    finally:
        mon.restoring = True
        restored = put(good)
        time.sleep(1)
        mon.restoring = False
    if restored != "2004":
        return "PROBLEM: the access rules were not restored. Run setup checks", False
    seen = any(a["rule"] == "access-rules-changed" and time.time() - a["last"] < 10 for a in mon.alerts)
    if changed != "2004":
        return f"The change was refused ({changed})", False
    return ("Change detected, rules restored", True) if seen else ("PROBLEM: the change raised no alert", False)


UPDATES = {"update-real": "real", "update-fake": "fake", "update-changed": "changed", "update-old": "old"}


def offer_update(mon, name):
    """Offers one prepared firmware to the real board and waits for what the board says about it."""
    ready, shown = os.path.join(HERE, "updates_ready", UPDATES[name]), os.path.join(HERE, "mobius", "updates")
    with mon.lock:
        d = mon.devices.get("sensor01")
        if not d or not d["online"]:
            return "The board is offline", False
        running = d.get("fw")
    with open(os.path.join(ready, "manifest.txt"), encoding="ascii") as f:
        manifest = f.read()
    version = int(re.search(r"^version=(\d+)$", manifest, re.M).group(1))
    if name == "update-real" and running == version:
        return f"The board already runs version {version}", True
    started = mon.clock()
    try:
        # the program first, so the board never sees a new manifest with an old program
        for part in ("firmware.bin", "manifest.txt"):
            shutil.copyfile(os.path.join(ready, part), os.path.join(shown, part + ".new"))
            os.chmod(os.path.join(shown, part + ".new"), 0o644)
            os.replace(os.path.join(shown, part + ".new"), os.path.join(shown, part))
        while mon.clock() - started < 90:
            time.sleep(0.5)
            with mon.lock:
                note = d.get("update") if d.get("update_at", 0) > started else None
            if note and not note.startswith("failed"):
                good = note.startswith("installed" if name == "update-real" else "refused")
                return f"Board {note}" if good else f"PROBLEM: board {note}", good
        return "PROBLEM: no answer from the board", False
    finally:
        try:
            os.remove(os.path.join(shown, "manifest.txt"))
        except OSError:
            pass


# sent with the certificate of sensor02b, the SIMULATED sensor. The ESP32 takes no part
#          messages, topic, temperature, alert to wait for, answer
AS_SENSOR = {"topic": (1, "campus/sensor01/telemetry", 26.5, "topic-violation", "Broker denied a message on sensor01's topic"),
             "value": (1, "campus/sensor02b/telemetry", 99.9, "impossible-value", "Impossible reading caught"),
             "flood": (30, "campus/sensor02b/telemetry", 26.5, "message-flood", "Message flood noticed")}


def sensor_attack(args, mon, name):
    messages, topic, temp, rule, answer = AS_SENSOR[name]
    c = make_client(args, "attack-test", "sensor02b")
    c.connect(args.broker, args.port, 10)
    c.loop_start()
    try:
        time.sleep(0.5)
        started = mon.clock()
        for i in range(messages):
            c.publish(topic, json.dumps({"device": "sensor02b", "temp": temp, "humidity": 58.0, "seq": 900000 + i,
                                         "source": "simulated", "ts": int(time.time())}), 1)
            time.sleep(0.05)
        while mon.clock() - started < 10:
            time.sleep(0.1)
            with mon.lock:
                if any(a["rule"] == rule and a["last"] >= started for a in mon.alerts):
                    return answer, True
        return f"PROBLEM: no alert for {name}", False
    finally:
        c.disconnect()
        c.loop_stop()


ATTACKS = {**{u: ("", None, 0) for u in AS_SENSOR}, **{u: ("", None, 0) for u in UPDATES}, "identity": ("the fake bridge app", None, 0), "rules": ("", None, 0),
           "unknown": ("a client with no certificate", None, 3), "revoked": ("the revoked sensor02", "sensor02", 1)}
busy = threading.Lock()


def run_attack(args, mon, name):
    label, cert, times = ATTACKS[name]
    if not busy.acquire(blocking=False):
        return {"ok": False, "text": "An attack is already running"}
    try:
        if name == "rules" or name in UPDATES:
            text, ok = change_rules(mon) if name == "rules" else offer_update(mon, name)
            with mon.lock:
                mon.add_log(text, "good" if ok else "bad")
            return {"ok": ok, "text": text}
        if name in AS_SENSOR:
            text, ok = sensor_attack(args, mon, name)
            with mon.lock:
                mon.add_log(text, "good" if ok else "bad")
            return {"ok": ok, "text": text}
        results = fake_identity() if name == "identity" else []
        for i in range(times):
            results.append(try_connect(args, f"attacker-{i}", cert))
            time.sleep(0.6)
    except (OSError, ValueError, KeyError, TypeError) as e:
        results = [f"error: {e}"]
    finally:
        busy.release()
    if all(r == "refused" for r in results):
        text, ok = f"{'Mobius front door' if name == 'identity' else 'Broker'} refused {label}", True
    elif "accepted" in results:
        text, ok = f"PROBLEM: the gateway accepted {label}", False
    else:
        text, ok = f"Test did not finish ({results[-1]})", False
    with mon.lock:
        mon.add_log(text, "good" if ok else "bad")
    return {"ok": ok, "text": text}


# ------------------------------------------------------------------ web page

def make_server(args, mon):
    with open(os.path.join(HERE, "web", "index.html"), "rb") as f:
        page = f.read()

    class Web(BaseHTTPRequestHandler):
        def reply(self, code, body, kind="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def signed_in(self):
            """Only the SSH tunnel and programs on this VM come from 127.0.0.1, so the SSH key is the login."""
            if self.client_address[0] == "127.0.0.1":
                return True
            self.reply(403, b"Not signed in. Open the dashboard with start.py on the admin laptop.\n", "text/plain")
            return False

        def do_GET(self):
            if not self.signed_in():
                return
            if self.path == "/":
                self.reply(200, page, "text/html")
            elif self.path in STATIC:
                with open(os.path.join(HERE, "web", self.path[1:]), "rb") as f:
                    self.reply(200, f.read(), "text/javascript")
            elif self.path == "/api/state":
                self.reply(200, mon.snapshot())
            elif self.path == "/api/health":
                self.reply(200, dict(health.latest)) if health.latest else self.reply(503, {"error": "not measured yet"})
            else:
                self.reply(404, {"error": "not found"})

        def do_POST(self):
            if self.path == "/onem2m/notify":
                return self.notify()
            if not self.signed_in():
                return
            name = self.path.removeprefix("/api/attack/")
            # other websites cannot send this header without permission
            if self.headers.get("X-Shadowhunter") != "1" or name not in ATTACKS:
                return self.reply(403, {"error": "not allowed"})
            self.reply(200, run_attack(args, mon, name))

        def notify(self):
            """Mobius calls this when the access rules change. Only containers on this VM may."""
            if ipaddress.ip_address(self.client_address[0]) not in ipaddress.ip_network("172.16.0.0/12"):
                return self.reply(403, {"error": "not allowed"})
            size = min(int(self.headers.get("Content-Length") or 0), 65536)
            try:
                sgn = json.loads(self.rfile.read(size)).get("m2m:sgn") or {}
            except (ValueError, AttributeError):
                sgn = {}
            if sgn and not sgn.get("vrq"):
                mon.rules_changed(sgn)
            self.send_response(200)
            self.send_header("X-M2M-RSC", "2000")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass

    return ThreadingHTTPServer((args.listen, args.web_port), Web)


def ticker(mon):
    while True:
        time.sleep(1)
        mon.tick()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--broker", default="gw.grp9.lab")
    p.add_argument("--port", type=int, default=8883)
    p.add_argument("--pki", default="~/pki")
    p.add_argument("--listen", default="0.0.0.0")
    p.add_argument("--web-port", type=int, default=8090)
    args = p.parse_args()
    mon = Monitor()
    watch_broker(args, mon)
    threading.Thread(target=follow_platform_log, args=(mon,), daemon=True).start()
    threading.Thread(target=ticker, args=(mon,), daemon=True).start()
    health.start()
    print(f"Dashboard ready on port {args.web_port}", flush=True)
    try:
        make_server(args, mon).serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
