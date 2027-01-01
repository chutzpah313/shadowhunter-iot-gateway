#!/usr/bin/env python3
"""Create the Mobius resources and access rules, then prove who can do what.

Safe to run again: anything that exists is kept.   python3 setup_mobius.py
"""
import sys

from cse import request

NOTIFY = ["http://192.0.2.10:1880/onem2m/notify", "http://192.0.2.10:8090/onem2m/notify"]
# CREATE 1  RETRIEVE 2  UPDATE 4  DELETE 8  NOTIFY 16  DISCOVER 32
rule = lambda who, acop: {"acor": [who], "acop": acop}
admin = [rule("CAdmin", 63)]


def make(label, origin, path, ty, body):
    status, rsc, data = request("admin", origin, "POST", path, body, ty)
    state = "created" if rsc == "2001" else "exists" if rsc == "4105" or status == 409 else f"FAILED {status}/{rsc} {data}"
    print(f"  {label:<34}{state}")
    return state


def link(path, kind, acp, owner="Csensor01"):
    status, rsc, data = request("admin", owner, "PUT", path, {kind: {"acpi": [acp]}})
    if rsc != "2004":                     # already linked: only the super user may change it again
        _, _, now = request("admin", "CAdmin", "GET", path)
        linked = bool(now) and acp in str(now)
        print(f"  protect {path:<29}{'already linked' if linked else f'FAILED {status}/{rsc} {data}'}")
    else:
        print(f"  protect {path:<29}linked to {acp}")


print("Resources")
ae = lambda rn, app: {"m2m:ae": {"rn": rn, "api": app, "rr": False, "srv": ["3"]}}
make("sensor01 device", "Csensor01", "/Mobius", 2, ae("sensor01", "Nshadowhunter.sensor"))
make("sensor02b device (simulated)", "Csensor02b", "/Mobius", 2, ae("sensor02b", "Nshadowhunter.sensor"))
make("bridge app", "Cbridge", "/Mobius", 2, ae("bridge", "Nshadowhunter.bridge"))
make("dashboard app", "Cdashboard", "/Mobius", 2, ae("dashboard", "Nshadowhunter.dashboard"))
make("sensor01/telemetry", "Csensor01", "/Mobius/sensor01", 3, {"m2m:cnt": {"rn": "telemetry", "lbl": ["telemetry"], "mni": 5000}})
make("sensor01/config", "Csensor01", "/Mobius/sensor01", 3, {"m2m:cnt": {"rn": "config", "mni": 10}})
make("sensor02b/telemetry", "Csensor02b", "/Mobius/sensor02b", 3, {"m2m:cnt": {"rn": "telemetry", "lbl": ["telemetry"], "mni": 5000}})
make("acp-telemetry", "CAdmin", "/Mobius", 1, {"m2m:acp": {"rn": "acp-telemetry", "pv": {"acr": [
    rule("Cbridge", 1), rule("Cdashboard", 34)] + admin}, "pvs": {"acr": admin}}})
make("acp-sensor01", "CAdmin", "/Mobius", 1, {"m2m:acp": {"rn": "acp-sensor01", "pv": {"acr": [
    rule("Csensor01", 2)] + admin}, "pvs": {"acr": admin}}})
make("acp-sensor02b", "CAdmin", "/Mobius", 1, {"m2m:acp": {"rn": "acp-sensor02b", "pv": {"acr": [
    rule("Csensor02b", 2)] + admin}, "pvs": {"acr": admin}}})
for app in ("bridge", "dashboard"):          # each app may see its own entry, nobody else may
    make(f"acp-{app}", "CAdmin", "/Mobius", 1, {"m2m:acp": {"rn": f"acp-{app}", "pv": {"acr": [
        rule(f"C{app}", 2)] + admin}, "pvs": {"acr": admin}}})
make("sensor02b/config", "Csensor02b", "/Mobius/sensor02b", 3, {"m2m:cnt": {"rn": "config", "mni": 10}})
make("alarm on access rule changes", "CAdmin", "/Mobius/acp-telemetry", 23, {"m2m:sub": {
    "rn": "sec-watch-acp", "enc": {"net": [1, 2]}, "nct": 1, "nu": NOTIFY}})
link("/Mobius/sensor01/telemetry", "m2m:cnt", "Mobius/acp-telemetry")
link("/Mobius/sensor01/config", "m2m:cnt", "Mobius/acp-sensor01")
link("/Mobius/sensor01", "m2m:ae", "Mobius/acp-sensor01")
link("/Mobius/sensor02b/telemetry", "m2m:cnt", "Mobius/acp-telemetry", "Csensor02b")
link("/Mobius/sensor02b", "m2m:ae", "Mobius/acp-sensor02b", "Csensor02b")
link("/Mobius/sensor02b/config", "m2m:cnt", "Mobius/acp-sensor02b", "Csensor02b")
link("/Mobius/bridge", "m2m:ae", "Mobius/acp-bridge", "Cbridge")
link("/Mobius/dashboard", "m2m:ae", "Mobius/acp-dashboard", "Cdashboard")

T = "/Mobius/sensor01/telemetry"
cin = {"m2m:cin": {"con": {"test": "access rule check"}}}
grab = {"m2m:acp": {"pv": {"acr": [rule("Cdashboard", 63)]}}}
TESTS = [
    ("P1 bridge stores a reading", "bridge", "Cbridge", "POST", T, cin, 4, "2001"),
    ("P2 dashboard reads the latest", "dashboard", "Cdashboard", "GET", T + "/la", None, None, "2000"),
    ("P3 dashboard discovers readings", "dashboard", "Cdashboard", "GET", T + "?fu=1&ty=4&lim=3", None, None, "2000"),
    ("P4 dashboard reads its own entry", "dashboard", "Cdashboard", "GET", "/Mobius/dashboard", None, None, "2000"),
    ("N1 dashboard tries to write", "dashboard", "Cdashboard", "POST", T, cin, 4, "4103"),
    ("N2 bridge tries to delete", "bridge", "Cbridge", "DELETE", T, None, None, "4103"),
    ("N3 dashboard reads device config", "dashboard", "Cdashboard", "GET", "/Mobius/sensor01/config", None, None, "4103"),
    ("N4 unknown app", "admin", "Chacker", "GET", T + "/la", None, None, "4107"),
    ("N5 dashboard edits the rules", "dashboard", "Cdashboard", "PUT", "/Mobius/acp-telemetry", grab, None, "4103"),
    ("S2 no client certificate", None, "Cdashboard", "GET", T + "/la", None, None, 400),
    ("S3 dashboard pretends to be bridge", "dashboard", "Cbridge", "POST", T, cin, 4, 403),
    ("S6 a sensor goes round the broker", "sensor01", "Csensor01", "GET", "/Mobius/sensor01", None, None, 403),
    ("N6 sensor02b reads sensor01", "admin", "Csensor02b", "GET", "/Mobius/sensor01", None, None, "4103"),
    ("N7 dashboard reads the bridge entry", "dashboard", "Cdashboard", "GET", "/Mobius/bridge", None, None, "4103"),
    ("N8 bridge reads the dashboard entry", "bridge", "Cbridge", "GET", "/Mobius/dashboard", None, None, "4103"),
    ("S7 revoked device certificate", "sensor02", "Csensor02", "GET", "/Mobius", None, None, 400),
]
print("\nTests" + " " * 33 + "expected  actual")
bad = 0
for name, cert, origin, method, path, body, ty, want in TESTS:
    try:
        status, rsc, _ = request(cert, origin, method, path, body, ty)
        got = rsc if isinstance(want, str) else status
        # a number means nginx must refuse it, so Mobius must not have answered
        ok = got == want and (isinstance(want, str) or rsc is None)
    except OSError as e:
        got, ok = f"error {e}", False
    bad += not ok
    print(f"  {name:<36}{want!s:<10}{got!s:<8}{'ok' if ok else 'WRONG'}")
print(f"\n{len(TESTS) - bad} of {len(TESTS)} tests passed")
sys.exit(bool(bad))
