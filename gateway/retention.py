#!/usr/bin/env python3
"""Deletes old readings from Mobius. Mobius 3.0.1 stores an age limit (mia) for a container but does not act on it.

  python3 retention.py          deletes readings older than 30 days from both telemetry containers (runs every hour)
  python3 retention.py test     proves it on a separate container with a limit of 20 seconds, then removes that container
"""
import sys
import time

from cse import request

DAYS = 30
CONTAINERS = ("/Mobius/sensor01/telemetry", "/Mobius/sensor02b/telemetry")


def ask(method, path, body=None, ty=None):
    status, rsc, data = request("admin", "CAdmin", method, path, body, ty)
    return rsc, data


def clean(container, limit):
    """Deletes readings older than limit seconds. Returns how many."""
    deleted = 0
    before = time.strftime("%Y%m%dT%H%M%S", time.gmtime(time.time() - limit))
    while True:
        rsc, data = ask("GET", f"{container}?fu=1&ty=4&crb={before}&lim=200")
        if rsc != "2000":
            raise SystemExit(f"cannot read {container}: {rsc}")
        old = (data or {}).get("m2m:uril") or []
        done = sum(ask("DELETE", "/" + path.lstrip("/"))[0] == "2002" for path in old)
        deleted += done
        if not done:
            return deleted


def count(container):
    _, data = ask("GET", f"{container}?fu=1&ty=4&lim=1000")
    return len((data or {}).get("m2m:uril") or [])


def oldest(container):
    _, data = ask("GET", container + "/ol")
    return ((data or {}).get("m2m:cin") or {}).get("ct", "none")


def test():
    box = "/Mobius/retention-test"
    say = lambda text: print(time.strftime("%H:%M:%S", time.gmtime()), text, flush=True)
    print("Retention test on the real Mobius, separate container, limit 20 s.", time.strftime("%Y-%m-%d UTC", time.gmtime()))
    ask("DELETE", box)
    rsc, data = ask("POST", "/Mobius", {"m2m:cnt": {"rn": "retention-test"}}, 3)
    if rsc != "2001":
        raise SystemExit(f"cannot create the test container: {rsc} {data}")
    try:
        for i in range(3):
            ask("POST", box, {"m2m:cin": {"con": {"old": i}}}, 4)
        say(f"3 readings stored, container holds {count(box)}")
        time.sleep(24)
        for i in range(2):
            ask("POST", box, {"m2m:cin": {"con": {"new": i}}}, 4)
        full = count(box)
        say(f"24 s later 2 new readings stored, container holds {full}")
        deleted = clean(box, 20)
        left, latest = count(box), ask("GET", box + "/la")[1]["m2m:cin"]["con"]
        say(f"cleanup deleted {deleted}, container holds {left}, latest is {latest}")
        good = (full, deleted, left, latest) == (5, 3, 2, {"new": 1})
        print("ok: only the old readings were deleted" if good else "WRONG")
        return good
    finally:
        ask("DELETE", box)


if sys.argv[1:] == ["test"]:
    sys.exit(not test())
for c in CONTAINERS:
    print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), f"{c}: limit {DAYS} days, {clean(c, DAYS * 86400)} old readings deleted, "
          f"oldest left {oldest(c)}", flush=True)
