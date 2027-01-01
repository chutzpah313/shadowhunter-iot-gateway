"""SHADOWHUNTER dashboard with Grafana, Node-RED and a phone remote.   python start.py

Dashboard:   http://127.0.0.1:8091   opens by itself, only this laptop can open it
Phone:       press Phone remote and scan the QR code. The phone must be on this laptop's Mobile hotspot

Live data needs the gateway VM and SHADOWHUNTER_Final/laptop/demo.py. Without them the page can show demo data.
Grafana and Node-RED run on the VM. tool_proxy.py shows them inside the page.

The QR code holds a secret that never travels over the network. The phone signs every
command with it, each command works only once and only the first phone that pairs is accepted.
"""
import argparse
import hashlib
import hmac
import ipaddress
import json
import os
import queue
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import tool_proxy

HERE = os.path.dirname(os.path.abspath(__file__))
HOTSPOT = "192.0.2.20"                       # address of a Windows Mobile hotspot
p = argparse.ArgumentParser()
p.add_argument("--phone-ip", default=HOTSPOT, help="laptop address the phone can reach")
p.add_argument("--vm", default="192.0.2.10", help="address of your own VM")
p.add_argument("--tunnel-port", type=int, default=18090, help="laptop end of the SSH tunnel to the live dashboard")
p.add_argument("--screen-port", type=int, default=8091)
p.add_argument("--phone-port", type=int, default=8092)
p.add_argument("--nodered-port", type=int, default=8093)
p.add_argument("--grafana-port", type=int, default=8094)
p.add_argument("--vm-nodered", type=int, default=1880, help="Node-RED port on the VM")
p.add_argument("--vm-grafana", type=int, default=3000, help="Grafana port on the VM")
p.add_argument("--no-browser", action="store_true")
a = p.parse_args()
VM = a.vm
GATEWAY = f"http://127.0.0.1:{a.tunnel_port}"    # the live dashboard answers only through SSH, so the SSH key is the login

GATEWAY_ATTACKS = {"unknown": "unknown", "stolen": "revoked", "fakeapp": "identity", "rules": "rules",
                   "value": "value", "topic": "topic", "flood": "flood"}      # these three use the simulated sensor02b
BOARD_ATTACKS = {}      # the ESP32 is shared, so nothing is sent to it
COMMANDS = {"ping", *(f"fire:{x}" for x in [*GATEWAY_ATTACKS, *BOARD_ATTACKS])}
# the broker is not tried here: a connection without a certificate would raise a false alert
SERVICES = {"mobius": 8443, "dashboard": 8090, "nodered": a.vm_nodered, "grafana": a.vm_grafana}
direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))    # never through a proxy


def say(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


class Remote:
    """Decides which phone may send commands."""

    def __init__(self):
        self.lock = threading.Lock()
        self.renew()

    def renew(self):
        with self.lock:
            self.key, self.phone, self.last, self.seen, self.fired = secrets.token_bytes(16), None, 0, 0, 0

    def check(self, body):
        """Returns the command, or raises PermissionError with the reason."""
        phone, n, cmd, mac = (body.get(k) for k in ("id", "n", "c", "m"))
        if not (isinstance(phone, str) and re.fullmatch(r"[0-9a-f]{16}", phone) and type(n) is int
                and isinstance(cmd, str) and isinstance(mac, str) and mac.isascii()):
            raise PermissionError("bad request")
        with self.lock:
            good = hmac.new(self.key, f"{phone}|{n}|{cmd}".encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(good, mac):
                raise PermissionError("wrong code")
            if self.phone not in (None, phone):
                raise PermissionError("another phone is paired")
            if n <= self.last or cmd not in COMMANDS:
                raise PermissionError("old or unknown command")
            new, self.phone, self.last, self.seen = self.phone is None, phone, n, time.time()
            if cmd != "ping":
                if time.time() - self.fired < 0.4:
                    raise BlockingIOError
                self.fired = time.time()
        if new:
            say("Phone paired")
            tell("paired")
        return cmd


remote = Remote()
screens, screens_lock = set(), threading.Lock()
status = {"busy": None, "caught": [], "demo": False}     # what the big screen reports
note = {"n": 0, "text": ""}                     # last attack result, shown on the phone
gateway = {"up": False, "board": False}
latest = {"state": None, "at": 0.0}             # last answer of the gateway
second = {}                                     # history of the second sensor on a board, the gateway keeps only the first
services = {name: None for name in SERVICES}    # answer time in ms, None when it does not answer
last_intruder = 0.0
tunnel = None                                   # the ssh program, if this window started it


def tell(kind, **data):
    with screens_lock:
        for q in screens:
            try:
                q.put_nowait({"kind": kind, **data})
            except queue.Full:
                pass


def intruder(who, why):
    global last_intruder
    if time.time() - last_intruder > 6:         # one visit on screen per burst
        last_intruder = time.time()
        say(f"Refused a remote command from {who}: {why}")
        tell("intruder")


def to_board(word, presses):
    """Asks the board over USB. Without USB, the BOOT button does the same."""
    by_hand = f"Press BOOT {presses} on the board"
    try:
        import serial
        import serial.tools.list_ports
    except ImportError:
        return by_hand
    ports = sorted((x for x in serial.tools.list_ports.comports() if x.vid in (0x1A86, 0x10C4, 0x0403, 0x303A)),
                   key=lambda x: x.vid == 0x303A)
    if not ports:
        return by_hand
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = ports[0].device, 115200, 0.3
    s.dtr = s.rts = False                       # do not reset the board
    try:
        s.open()
        with s:
            time.sleep(0.3)
            s.reset_input_buffer()
            s.write(f"attack {word}\n".encode())
            end = time.time() + 4
            while time.time() < end:
                line = s.readline().decode(errors="ignore").strip()
                if line.startswith("ATTACK"):
                    return "The board started it"
                if line.startswith("ERR"):
                    return "Board: " + line[4:]
    except (serial.SerialException, OSError):
        pass
    return by_hand


def live_attack(name):
    """Runs the real attack against your own gateway. The page shows it only when the gateway raises the alert."""
    if name in BOARD_ATTACKS:
        text = to_board(*BOARD_ATTACKS[name])
    else:
        try:
            r = urllib.request.Request(f"{GATEWAY}/api/attack/{GATEWAY_ATTACKS[name]}", method="POST",
                                       headers={"X-Shadowhunter": "1"})
            text = str(json.load(direct.open(r, timeout=40)).get("text", ""))[:160]
        except (OSError, ValueError):
            text = "The gateway did not answer"
    say(f"{name}: {text}")
    result(name, text)


def result(name, text):
    note.update(n=note["n"] + 1, text=text)
    tell("result", attack=name, text=text)


def fire(name):
    """Demo data: the page plays it. Otherwise it is a real test on your own gateway and board."""
    if status["demo"]:
        tell("fire", attack=name)
    elif not gateway["up"]:
        result(name, "The gateway is off, so nothing was sent")
    else:
        tell("started", attack=name)
        threading.Thread(target=live_attack, args=(name,), daemon=True).start()


def keep_tunnel():
    """Signs in to the VM with the SSH key and forwards the live dashboard. Uses a tunnel that is already open."""
    global tunnel
    key = os.path.expanduser("~/.ssh/shadowhunter_vm")
    while True:
        try:
            socket.create_connection(("127.0.0.1", a.tunnel_port), timeout=1).close()
        except OSError:
            if tunnel is None or tunnel.poll() is not None:
                tunnel = subprocess.Popen(
                    ["ssh", "-N", "-L", f"127.0.0.1:{a.tunnel_port}:127.0.0.1:8090", "-i", key, "-o", "IdentitiesOnly=yes",
                     "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes", "-o", "ConnectTimeout=8",
                     "-o", "ServerAliveInterval=5", f"labadmin@{VM}"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(10)


def follow_gateway():
    """Asks the live dashboard on the VM for its state, once a second."""
    while True:
        try:
            d = json.load(direct.open(f"{GATEWAY}/api/state", timeout=2))
            for name, dev in d["devices"].items():
                points = second.setdefault(name, deque(maxlen=400))
                if isinstance(dev.get("temp2"), (int, float)) and (not points or dev["last"] - points[-1][0] >= 1):
                    points.append((dev["last"], dev["temp2"], dev.get("humidity2")))
                dev["points2"] = [x for x in points if d["now"] - x[0] <= 180]
            latest.update(state=d, at=time.time())
            gateway.update(up=True, board=bool((d["devices"].get("sensor01") or {}).get("online")))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            gateway.update(up=False, board=False)
            time.sleep(1)
        time.sleep(0.9)


def check_services():
    """Measures how fast each service on the VM accepts a connection."""
    def one(name, port):
        start = time.perf_counter()
        try:
            socket.create_connection((VM, port), timeout=1.5).close()
            services[name] = round((time.perf_counter() - start) * 1000, 1)
        except OSError:
            services[name] = None
    while True:
        checks = [threading.Thread(target=one, args=x, daemon=True) for x in SERVICES.items()]
        for c in checks:
            c.start()
        for c in checks:
            c.join()
        time.sleep(4)


class Base(BaseHTTPRequestHandler):
    timeout = 20

    def reply(self, code, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def file(self, name):
        with open(os.path.join(HERE, "web", name), "rb") as f:
            self.reply(200, f.read(), "text/html")

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= 2000:
            raise ValueError
        data = json.loads(self.rfile.read(n))
        if not isinstance(data, dict):
            raise ValueError
        return data

    def log_message(self, *x):
        pass


class Screen(Base):
    """Only reachable from this laptop."""

    def allowed(self):
        return self.headers.get("Host") in (f"127.0.0.1:{a.screen_port}", f"localhost:{a.screen_port}")

    def do_GET(self):
        if not self.allowed():
            return self.reply(403, {})
        if self.path == "/":
            return self.file("index.html")
        if self.path == "/api/state":
            return self.reply(200, {"up": gateway["up"], "at": latest["at"], "state": latest["state"], "services": services,
                                    "ports": SERVICES, "vm": VM, "nodered": a.nodered_port, "grafana": a.grafana_port,
                                    "phone": {"ready": phone_ready.is_set(), "paired": remote.phone is not None,
                                              "seen": remote.seen}})
        if self.path == "/api/pair":
            return self.reply(200, {"url": f"http://{a.phone_ip}:{a.phone_port}/#{remote.key.hex()}", "ready": phone_ready.is_set(),
                                    "paired": remote.phone is not None})
        if self.path != "/api/events":
            return self.reply(404, {})
        q = queue.Queue(200)
        with screens_lock:
            screens.add(q)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            while True:
                try:
                    line = f"data: {json.dumps(q.get(timeout=5))}\n\n"
                except queue.Empty:
                    line = ": still here\n\n"
                self.wfile.write(line.encode())
                self.wfile.flush()
        except OSError:
            pass
        finally:
            with screens_lock:
                screens.discard(q)

    def do_POST(self):
        # other websites cannot send this header without permission
        if not self.allowed() or self.headers.get("X-Shadowhunter") != "1":
            return self.reply(403, {})
        try:
            d = self.body()
        except (ValueError, OSError):
            return self.reply(400, {})
        if self.path == "/api/state":
            status.update({k: d[k] for k in status if k in d})
        elif self.path == "/api/new-phone":
            remote.renew()
        else:
            return self.reply(404, {})
        self.reply(200, {})


class Phone(Base):
    """The only part other devices on the hotspot can reach."""

    def do_GET(self):
        if self.path == "/" and self.headers.get("Host") == f"{a.phone_ip}:{a.phone_port}":
            return self.file("remote.html")
        self.reply(404, {})

    def do_POST(self):
        if self.path != "/cmd":
            return self.reply(404, {})
        try:
            cmd = remote.check(self.body())
        except PermissionError as e:
            intruder(self.client_address[0], e)
            return self.reply(403, {"error": str(e)})
        except BlockingIOError:
            return self.reply(429, {"error": "too fast"})
        except (ValueError, OSError):
            return self.reply(400, {})
        if cmd.startswith("fire:"):
            fire(cmd[5:])
        with screens_lock:
            open_screens = len(screens)
        self.reply(200, {**status, "screen": open_screens > 0, "gateway": gateway, "note": note})


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


phone_ready = threading.Event()


def serve_phone():
    """The hotspot can be turned on later, so keep trying."""
    told = False
    while True:
        try:
            server = Server((a.phone_ip, a.phone_port), Phone)
        except OSError as e:
            if not told:
                say(f"Phone remote is waiting for {a.phone_ip}. Turn on Mobile hotspot. ({e.strerror or e})")
                told = True
            time.sleep(2)
            continue
        say(f"Phone remote ready on {a.phone_ip}:{a.phone_port}")
        phone_ready.set()
        tell("phone-ready")
        server.serve_forever()


def main():
    ip = ipaddress.ip_address(a.phone_ip)
    if not ip.is_private or ip.is_unspecified:
        sys.exit("Use the laptop's own private address, not 0.0.0.0 or a public one.")
    try:
        screen = Server(("127.0.0.1", a.screen_port), Screen)
    except OSError:
        sys.exit(f"Port {a.screen_port} is in use. Is start.py already running in another window?")
    threading.Thread(target=serve_phone, daemon=True).start()
    threading.Thread(target=keep_tunnel, daemon=True).start()
    threading.Thread(target=follow_gateway, daemon=True).start()
    threading.Thread(target=check_services, daemon=True).start()
    url = f"http://127.0.0.1:{a.screen_port}"
    for name, port, vm_port in (("Node-RED", a.nodered_port, a.vm_nodered), ("Grafana", a.grafana_port, a.vm_grafana)):
        try:
            tool_proxy.serve(port, (VM, vm_port), url, tool_proxy.OPEN_FLOW if name == "Node-RED" else b"")
        except OSError:
            say(f"{name} cannot be shown in the page, because port {port} is in use on this laptop")
    say(f"Dashboard: {url}   (Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        screen.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if tunnel:
            tunnel.terminate()


if __name__ == "__main__":
    main()
