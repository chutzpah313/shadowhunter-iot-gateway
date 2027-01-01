#!/usr/bin/env python3
"""Lists every Mobius resource with its access rule, then the rules and subscriptions. Changes nothing."""
import json
import time

from cse import request

get = lambda p: request("admin", "CAdmin", "GET", p)
NAMES = {1: "ACP", 2: "AE", 3: "container", 5: "CSE", 9: "group", 23: "subscription"}
print("Mobius resources", time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
status, rsc, tree = get("/Mobius?fu=1&rcn=6") if False else get("/Mobius?fu=1")
paths = [p for p in (tree or {}).get("m2m:uril", []) if "/telemetry/4-" not in p]
details, seen = [], []
for p in paths:
    s, r, body = get("/" + p.lstrip("/"))
    if r != "2000" or not body:
        seen.append((p, "?", f"admin gets {r or s}"))
        continue
    o = next(iter(body.values()))
    if o.get("ty") == 4:
        continue
    seen.append((p, NAMES.get(o.get("ty"), o.get("ty")), ", ".join(o.get("acpi", [])) or "none"))
    if o.get("ty") in (1, 23):
        details.append((p, body))
print(f"{'resource':<44}{'type':<14}access rule")
for row in sorted(seen):
    print(f"{row[0]:<44}{str(row[1]):<14}{row[2]}")
for p, body in details:
    print(f"\n--- {p}\n{json.dumps(body, indent=1)}")
