"""Health of the gateway, read only. The live dashboard shows it at /api/health. Needs no extra rights.

Port 8883 is not tried: a connection without a certificate would raise a false alert.
"""
import os
import shutil
import socket
import subprocess
import threading
import time
from email.utils import parsedate_to_datetime

HOME = os.path.expanduser("~")
UNITS = {"Mosquitto": "snap.mosquitto.mosquitto", "Bridge": "bridge", "Log shipper": "logshipper"}
#              container                      port to time, on this VM
CONTAINERS = {"Mobius": ("shadowhunter-cse-mobius-1", None), "nginx": ("shadowhunter-cse-nginx-1", ("192.0.2.10", 8443)),
              "Node-RED": ("lab7-nodered-1", ("127.0.0.1", 1880)), "Grafana": ("lab7-grafana-1", ("127.0.0.1", 3000)),
              "InfluxDB": ("lab7-influxdb-1", None)}
CERTS = {"CA": "pki/ca.crt", "Gateway": "pki/server.crt", "Bridge": "pki/bridge.crt", "Dashboard": "pki/dashboard.crt",
         "Admin": "pki/admin.crt", "Log shipper": "pki/logshipper.crt", "ESP32": "shadowhunter/sensor01-esp32.crt",
         "Sensor 2, simulated": "pki/sensor02b.crt", "Old sensor01": "pki/sensor01.crt"}
latest = {}


def run(*command):
    return subprocess.run(command, capture_output=True, text=True, timeout=8).stdout


def try_or_none(f, *a):
    try:
        return f(*a)
    except (OSError, ValueError, IndexError, KeyError, TypeError, subprocess.SubprocessError):
        return None


def cpu_times():
    with open("/proc/stat") as f:
        n = [int(x) for x in f.readline().split()[1:9]]
    return n[3] + n[4], sum(n)


def memory():
    with open("/proc/meminfo") as f:
        m = {k: int(v.split()[0]) for k, v in (line.split(":") for line in f)}
    return round(100 - 100 * m["MemAvailable"] / m["MemTotal"])


def disk():
    d = shutil.disk_usage("/")
    return round(100 * d.used / (d.used + d.free))


def uptime():
    with open("/proc/uptime") as f:
        return int(float(f.read().split()[0]))


def firewall():
    with open("/etc/ufw/ufw.conf") as f:
        enabled = "ENABLED=yes" in f.read().split()
    return enabled and run("systemctl", "is-active", "ufw").strip() == "active"


def answer_ms(address):
    start = time.perf_counter()
    socket.create_connection(address, timeout=1.5).close()
    return round((time.perf_counter() - start) * 1000, 1)


def services():
    out = [{"name": n, "running": run("systemctl", "is-active", u).strip() == "active", "ms": None} for n, u in UNITS.items()]
    up = try_or_none(lambda: run("docker", "ps", "--format", "{{.Names}}").split()) or []
    for name, (container, address) in CONTAINERS.items():
        ms = try_or_none(answer_ms, address) if address else None
        out.append({"name": name, "running": container in up and (address is None or ms is not None), "ms": ms})
    return out


def days_left(path):
    end = run("openssl", "x509", "-noout", "-enddate", "-in", os.path.join(HOME, path)).strip().split("=")[1]
    month, day, clock, year, zone = end.split()
    return int((parsedate_to_datetime(f"{day} {month} {year} {clock} {zone}").timestamp() - time.time()) // 86400)


def keep_measuring():
    before, certs, checked = try_or_none(cpu_times), [], 0
    while True:
        time.sleep(5)
        now = try_or_none(cpu_times)
        busy = round(100 - 100 * (now[0] - before[0]) / (now[1] - before[1])) if now and before and now[1] > before[1] else None
        before = now
        if time.time() - checked > 300:
            certs, checked = [{"name": n, "days_left": try_or_none(days_left, p)} for n, p in CERTS.items()], time.time()
        latest.update(at=time.time(), cpu_percent=busy, memory_percent=try_or_none(memory), disk_percent=try_or_none(disk),
                      uptime_seconds=try_or_none(uptime), services=try_or_none(services), certificates=certs,
                      firewall_on=try_or_none(firewall))


def start():
    threading.Thread(target=keep_measuring, daemon=True).start()
