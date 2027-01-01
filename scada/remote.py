"""The phone remote. It is closed until someone presses Phone remote on the laptop page.

The QR code holds a random secret. The phone signs every command with it (HMAC-SHA256), each command works
once and only the first phone is accepted. The phone can only name one of the seven attacks below.
Nothing here can reach the ESP32: the gateway runs the three sensor attacks as the simulated sensor02b.
"""
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# name on the phone: name on the gateway. The gateway also knows firmware updates for the board. They are left out on purpose
ATTACKS = {"unknown": "unknown", "stolen": "revoked", "topic": "topic", "value": "value", "flood": "flood",
           "fakeapp": "identity", "rules": "rules"}


class Server(ThreadingHTTPServer):
    """Never shares its port. Windows would otherwise let two programs listen on the same one."""
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        pass


class Remote:
    def __init__(self, ip, port, page, tunnel, gateway_up):
        address = ipaddress.ip_address(ip)
        if not address.is_private or address.is_unspecified:
            raise SystemExit("Use the laptop's own private address for the phone, not 0.0.0.0 or a public one.")
        self.ip, self.port, self.page, self.tunnel = ip, port, page, tunnel
        self.gateway_up = gateway_up
        self.lock = threading.Lock()
        self.server, self.problem = None, ""
        self.simulation, self.screen_seen = False, 0.0          # what the laptop page shows
        self.orders, self.order_id = [], 0                      # attacks the page plays in the simulation
        self.busy, self.caught, self.note = None, [], {"n": 0, "text": ""}
        self.renew()

    # ---- open and close
    def renew(self):
        with self.lock:
            self.key, self.phone, self.last, self.fired = secrets.token_bytes(16), None, 0, 0.0

    def open(self):
        if self.server:
            return
        try:
            self.server = Server((self.ip, self.port), self.handler())
        except OSError as e:
            self.problem = "taken" if e.errno in (98, 48, 13, 10048, 10013) else "hotspot"
            return
        self.problem = ""
        self.renew()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        print(f"Phone remote open on {self.ip}:{self.port}", flush=True)

    def close(self):
        server, self.server, self.problem = self.server, None, ""
        self.renew()
        if server:
            server.shutdown()
            server.server_close()
            print("Phone remote closed", flush=True)

    def state(self):
        return {"open": self.server is not None, "paired": self.phone is not None, "problem": self.problem,
                "busy": self.busy, "orders": self.orders, "note": self.note}

    def link(self):
        return f"http://{self.ip}:{self.port}/#{self.key.hex()}"

    # ---- commands
    def check(self, body):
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
            if n <= self.last or cmd not in ("ping", *(f"fire:{x}" for x in ATTACKS)):
                raise PermissionError("old or unknown command")
            self.phone, self.last = phone, n
            if cmd != "ping":
                if self.busy or time.time() - self.fired < 1:
                    raise BlockingIOError
                self.fired = time.time()
                name = cmd[5:]
                if time.time() - self.screen_seen > 5:
                    self.say("Open the dashboard on the laptop first")
                elif self.simulation:
                    self.order_id += 1
                    self.orders = [*self.orders[-4:], {"id": self.order_id, "attack": name}]
                    self.done(name)
                    self.say("Simulation started")
                elif not self.gateway_up():
                    self.say("The gateway is off, nothing was sent")
                else:
                    self.busy = name
                    threading.Thread(target=self.run, args=(name,), daemon=True).start()

    def say(self, text):
        self.note = {"n": self.note["n"] + 1, "text": text}

    def done(self, name):
        if name not in self.caught:
            self.caught = [*self.caught, name]

    def run(self, name):
        """A real test on our own gateway. The laptop page shows it only when the gateway raises its alarm."""
        print(time.strftime("%H:%M:%S"), "phone started", name, flush=True)
        try:
            text, ok = self.on_gateway(ATTACKS[name])
        except (OSError, ValueError) as e:
            print("  ", e, flush=True)
            text, ok = "The gateway did not answer", False
        if ok:
            self.done(name)
        print("  ", text, flush=True)
        self.say(text)
        self.busy = None

    def on_gateway(self, name):
        ask = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        r = urllib.request.Request(f"http://127.0.0.1:{self.tunnel}/api/attack/{name}", data=b"", method="POST",
                                   headers={"X-Shadowhunter": "1"})
        try:
            with ask.open(r, timeout=40) as answer:
                d = json.load(answer)
        except urllib.error.HTTPError as e:
            return f"The gateway did not allow this test ({e.code})", False
        return str(d.get("text", ""))[:160], d.get("ok") is True

    # ---- the only part other devices on the hotspot can reach
    def handler(remote):
        class Phone(BaseHTTPRequestHandler):
            timeout = 20

            def do_GET(self):
                if self.path != "/" or self.headers.get("Host") != f"{remote.ip}:{remote.port}":
                    return self.reply(404, b"{}")
                with open(remote.page, "rb") as f:
                    self.reply(200, f.read(), "text/html")

            def do_POST(self):
                if self.path != "/cmd":
                    return self.reply(404, b"{}")
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    if not 0 < n <= 2000:
                        raise ValueError
                    body = json.loads(self.rfile.read(n))
                    if not isinstance(body, dict):
                        raise ValueError
                    remote.check(body)
                except PermissionError as e:
                    return self.reply(403, json.dumps({"error": str(e)}).encode())
                except BlockingIOError:
                    return self.reply(429, b'{"error": "too fast"}')
                except (ValueError, OSError):
                    return self.reply(400, b"{}")
                self.reply(200, json.dumps({"busy": remote.busy, "caught": remote.caught, "demo": remote.simulation,
                                            "screen": time.time() - remote.screen_seen < 5, "note": remote.note,
                                            "gateway": {"up": remote.gateway_up()}}).encode())

            def reply(self, code, body, kind="application/json"):
                self.send_response(code)
                for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(body))),
                             ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"),
                             ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")):
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *x):
                pass
        return Phone
