"""SHADOWHUNTER SCADA dashboard.   python start.py

Opens http://127.0.0.1:8095. Only this laptop can open it.
The page itself only reads. Attacks start only from the phone remote, which is closed until you press
Phone remote on the page. Nothing here can talk to the ESP32.
The older dashboard in the dashboard folder still works and may run at the same time.

The gateway answers only on its own address, so this uses the SSH tunnel on port 18090. If none is open it opens
one with your key. No password is stored. Grafana and Node-RED still ask for their own sign-in.
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

import tool_proxy
from remote import Remote, Server

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
p = argparse.ArgumentParser()
p.add_argument("--vm", default="labadmin@192.0.2.10")
p.add_argument("--key", default=os.path.expanduser("~/.ssh/shadowhunter_vm"))
p.add_argument("--tunnel-port", type=int, default=18090)
p.add_argument("--port", type=int, default=8095)
p.add_argument("--grafana-port", type=int, default=8096)
p.add_argument("--nodered-port", type=int, default=8097)
p.add_argument("--vm-grafana", type=int, default=3000)
p.add_argument("--vm-nodered", type=int, default=1880)
p.add_argument("--phone-ip", default="192.0.2.20", help="laptop address on its Mobile hotspot")
p.add_argument("--phone-port", type=int, default=8098)
p.add_argument("--no-browser", action="store_true")
a = p.parse_args()
FILES = {"/": ("index.html", "text/html"), "/controls.json": ("controls.json", "application/json")}
VM = a.vm.rpartition("@")[2]
tools = {"grafana": None, "nodered": None}      # laptop port, None when it does not answer
answers = {}                                    # answer time in ms, None when it does not answer
latest = {"up": False, "why": "tunnel", "at": 0.0, "state": None}


ask = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # never through a proxy
tunnel = None                                                           # only set when this program opened it
remote = Remote(a.phone_ip, a.phone_port, os.path.join(WEB, "remote.html"), a.tunnel_port,
                lambda: latest["up"])
stopping = threading.Event()
second = {}
latest_health = {"now": None}


def listening():
    try:
        socket.create_connection(("127.0.0.1", a.tunnel_port), timeout=1).close()
        return True
    except OSError:
        return False


def keep_tunnel():
    """Uses a tunnel that is already open. Otherwise opens one, and tries again at most every 10 seconds."""
    global tunnel
    told = False
    while not stopping.is_set():
        if (tunnel is None or tunnel.poll() is not None) and not listening():
            try:
                tunnel = subprocess.Popen(
                    ["ssh", "-N", "-L", f"127.0.0.1:{a.tunnel_port}:127.0.0.1:8090", "-i", a.key, "-o", "IdentitiesOnly=yes",
                     "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes", "-o", "ServerAliveInterval=5",
                     "-o", "ConnectTimeout=8", a.vm], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL if told else None)
                told = True                      # show the reason once, not every 10 seconds
            except OSError as e:
                print(f"ssh did not start: {e}", flush=True)
        stopping.wait(10)


def read_state():
    with ask.open(f"http://127.0.0.1:{a.tunnel_port}/api/state", timeout=3) as answer:
        d = json.load(answer)
    if not isinstance(d, dict) or not isinstance(d.get("devices"), dict):
        raise ValueError("unexpected answer")
    # the gateway keeps the history of only one sensor per board, so the second one is kept here
    for name, dev in d["devices"].items():
        points = second.setdefault(name, deque(maxlen=400))
        if isinstance(dev.get("temp2"), (int, float)) and (not points or dev["last"] - points[-1][0] >= 1):
            points.append((dev["last"], dev["temp2"], dev.get("humidity2")))
        dev["points2"] = [x for x in points if d["now"] - x[0] <= 180]
    return d


def follow():
    was = None
    while True:
        try:
            latest.update(state=read_state(), at=time.time(), up=True, why="")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            latest.update(up=False, state=None, why="refused" if getattr(e, "code", 0) == 403 else "tunnel")
        if latest["up"] != was:
            was = latest["up"]
            print("Live data arrives" if was else "No live data. Is the VM on? The page connects by itself", flush=True)
        time.sleep(1)


def follow_health():
    """CPU, memory, services, certificates and firewall of the gateway. None when the gateway does not offer it."""
    while True:
        try:
            with ask.open(f"http://127.0.0.1:{a.tunnel_port}/api/health", timeout=5) as answer:
                d = json.load(answer)
            latest_health["now"] = d if isinstance(d, dict) else None
        except urllib.error.HTTPError as e:  # 503 for the first seconds after a restart
            latest_health["now"] = {"starting": True} if e.code == 503 else None
        except (OSError, ValueError):
            latest_health["now"] = None
        time.sleep(5)


def check_tools():
    """Do the services accept a connection? Not Mosquitto: a try without a certificate would raise a false alarm."""
    while True:
        for name, port in (("grafana", a.vm_grafana), ("nodered", a.vm_nodered), ("mobius", 8443)):
            start = time.perf_counter()
            try:
                socket.create_connection((VM, port), timeout=1.5).close()
                answers[name] = round((time.perf_counter() - start) * 1000, 1)
            except OSError:
                answers[name] = None
            if name in tools:
                tools[name] = None if answers[name] is None else getattr(a, name + "_port")
        time.sleep(5)


class Page(BaseHTTPRequestHandler):
    timeout = 20

    def do_GET(self):
        url = urlsplit(self.path)
        if not self.allowed():
            return self.reply(403, b"{}")
        if url.path == "/api/state":
            if "sim" in parse_qs(url.query):    # sent by the page, not by other visitors
                remote.simulation, remote.screen_seen = parse_qs(url.query)["sim"][0] == "1", time.time()
            return self.reply(200, json.dumps({**latest, "health": latest_health["now"], "tools": tools, "answers": answers, "vm": VM, "phone": remote.state()}).encode())
        if self.path == "/api/pair":
            return self.reply(200, json.dumps({**remote.state(), "url": remote.link() if remote.server else ""}).encode())
        if self.path not in FILES:
            return self.reply(404, b"{}")
        name, kind = FILES[self.path]
        with open(os.path.join(WEB, name), "rb") as f:
            self.reply(200, f.read(), kind)

    def do_POST(self):
        # other websites cannot send this header without permission
        if not self.allowed() or self.headers.get("X-Shadowhunter") != "1":
            return self.reply(403, b"{}")
        action = {"/api/phone/open": remote.open, "/api/phone/close": remote.close, "/api/phone/new": remote.renew}.get(self.path)
        if not action:
            return self.reply(404, b"{}")
        action()
        self.reply(200, b"{}")

    def allowed(self):
        return self.headers.get("Host") in (f"127.0.0.1:{a.port}", f"localhost:{a.port}")

    def reply(self, code, body, kind="application/json"):
        self.send_response(code)
        for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                     ("X-Frame-Options", "DENY"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *x):
        pass


def main():
    try:
        server = Server(("127.0.0.1", a.port), Page)
    except OSError:
        sys.exit(f"Port {a.port} is in use. Is start.py already running in another window?")
    threading.Thread(target=keep_tunnel, daemon=True).start()
    threading.Thread(target=follow, daemon=True).start()
    url = f"http://127.0.0.1:{a.port}"
    threading.Thread(target=check_tools, daemon=True).start()
    threading.Thread(target=follow_health, daemon=True).start()
    for name, port, vm_port, extra in (("Grafana", a.grafana_port, a.vm_grafana, b""),
                                       ("Node-RED", a.nodered_port, a.vm_nodered, tool_proxy.OPEN_FLOW)):
        try:
            tool_proxy.serve(port, (VM, vm_port), url, extra)
        except OSError:
            print(f"{name} cannot be shown in the page, because port {port} is in use on this laptop")
    print(f"Dashboard: {url}   (Ctrl+C to stop)", flush=True)
    if not a.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stopping.set()
        remote.close()
        if tunnel and tunnel.poll() is None:
            tunnel.terminate()


if __name__ == "__main__":
    main()
