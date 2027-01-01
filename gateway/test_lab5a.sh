#!/bin/bash
# Lab 5A on a throwaway Mobius 3.0.1 with open settings, only on this machine. The project's Mobius is not touched.
# Two simulated bulbs, a user app and an intruder: discovery, commands through a subscription, then an access rule.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; T=$(mktemp -d); N=lab5a-test
trap 'kill $(jobs -p) 2>/dev/null; docker rm -f $N >/dev/null 2>&1; rm -rf "$T"' EXIT
mkdir "$T/data"; tar -C "$HERE/mobius/src" --exclude=conf.json --exclude=conf.seal.json --exclude=log -cf - . | (mkdir "$T/app"; tar -C "$T/app" -xf -); mkdir -p "$T/app/log"
cat > "$T/app/lab_conf.js" <<'J'
const fs=require('fs');const c={db:'sqlite',dbpass:'',cseBase:'Mobius',cseId:'/Mobius2',spId:'//lab5a',superUser:'S'+require('crypto').randomBytes(12).toString('hex'),csebaseport:'7579'};
fs.writeFileSync('conf.json',JSON.stringify(c));require('/app/mobius/conf_seal').seal('/app/conf.json',c);
J
docker run -d --name $N --network host -u 1000:1000 -v "$T/app:/app" -v "$T/data:/data" -w /app -e MOBIUS_SQLITE_PATH=/data/m.db --entrypoint sh nodered/node-red:4.0 -c 'sed -i "s/7579/17579/" lab_conf.js; node lab_conf.js && exec node mobius.js sqlite' >/dev/null
for _ in $(seq 40); do curl -s -o /dev/null -m 1 http://127.0.0.1:17579/Mobius -H "X-M2M-Origin: CuserApp" -H "X-M2M-RI: 1" -H "X-M2M-RVI: 3" && break; sleep 0.5; done
python3 - <<'P'
import http.client, json, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def call(who, method, path, body=None, ty=None):
    h = {"X-M2M-Origin": who, "X-M2M-RI": uuid.uuid4().hex, "X-M2M-RVI": "3", "Accept": "application/json"}
    if body: h["Content-Type"] = "application/json" + (f";ty={ty}" if ty else "")
    c = http.client.HTTPConnection("127.0.0.1", 17579, timeout=8)
    c.request(method, "/Mobius" + path, json.dumps(body) if body else None, h)
    r = c.getresponse(); raw = r.read()
    try: raw = json.loads(raw)
    except ValueError: pass
    return r.getheader("X-M2M-RSC"), raw

good = total = 0
def show(name, want, got, extra=""):
    global good, total
    total += 1; good += want == got
    print(f"{'ok   ' if want == got else 'WRONG'} {name:<52}{got} {extra}", flush=True)

class Bulb:
    def __init__(self, name, port):
        self.name, self.state, bulb = name, "off", self
        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
                self.send_response(200); self.send_header("X-M2M-RSC", "2000"); self.send_header("Content-Length", "0"); self.end_headers()
                cin = body.get("m2m:sgn", {}).get("nev", {}).get("rep", {}).get("m2m:cin")
                if cin and cin["con"] in ("on", "off"):
                    bulb.state = cin["con"]; print(f"      {bulb.name}: *** LIGHT {bulb.state.upper()} ***", flush=True)
                    call("C" + name, "POST", f"/{name}/status", {"m2m:cin": {"con": bulb.state}}, 4)
            def log_message(self, *a): pass
        threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever, daemon=True).start()
        me, url = "C" + name, f"http://127.0.0.1:{port}/notify"
        r = [call(me, "POST", "", {"m2m:ae": {"rn": name, "api": "Nlightbulb", "rr": True, "poa": [url], "srv": ["3"]}}, 2)[0]]
        for c in ("status", "control"):
            r.append(call(me, "POST", f"/{name}", {"m2m:cnt": {"rn": c, "lbl": [c, "light"]}}, 3)[0])
        r.append(call(me, "POST", f"/{name}/status", {"m2m:cin": {"con": "off"}}, 4)[0])
        r.append(call(me, "POST", f"/{name}/control", {"m2m:sub": {"rn": "sub-ctrl", "nu": [url], "nct": 1, "enc": {"net": [3]}}}, 23)[0])
        show(f"{name} registers (5 creations)", "2001 " * 5, " ".join(r) + " ")

print("Lab 5A, simulated bulbs, throwaway Mobius 3.0.1 on SQLite", time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
bulbs = [Bulb("bulb1", 17001), Bulb("bulb2", 17002)]
U, X = "CuserApp", "Cintruder"
show("user app registers", "2001", call(U, "POST", "", {"m2m:ae": {"rn": "userApp", "api": "NuserApp", "rr": False, "srv": ["3"]}}, 2)[0])
find = lambda who, label: sorted((call(who, "GET", f"?fu=1&ty=3&lbl={label}")[1] or {}).get("m2m:uril", []))
controls = find(U, "control")
show("discovery by label finds both controls", 2, len(controls), str(controls))
show("discovery by label finds both status", 2, len(find(U, "status")))
send = lambda who, path, v: call(who, "POST", path, {"m2m:cin": {"con": v}}, 4)[0]
show("user app switches bulb1 on", "2001", send(U, "/bulb1/control", "on")); time.sleep(1)
show("bulb1 is on, bulb2 is still off", "on off", " ".join(b.state for b in bulbs))
show("all on, using the discovered paths", "2001 2001", " ".join(send(U, p[p.index("/"):] if not p.startswith("/") else p[7:], "on") for p in controls)); time.sleep(1)
show("latest status of both", "on on", " ".join(call(U, "GET", f"/{b.name}/status/la")[1]["m2m:cin"]["con"] for b in bulbs))
rsc, body = call(U, "POST", "/userApp", {"m2m:grp": {"rn": "grpControl", "mt": 3, "mnm": 5, "mid": ["Mobius/bulb1/control", "Mobius/bulb2/control"]}}, 9)
print(f"note  group resource on SQLite: {rsc}. The sheet says groups need the MySQL version, so fan-out was not tested here")
print("\nBefore the access rule")
show("intruder switches bulb2 off", "2001", send(X, "/bulb2/control", "off")); time.sleep(1)
show("intruder discovers containers", 4, len(find(X, "light")))
print("\nAfter bulb2 adds its access rule (user app 35 = create, retrieve, discover)")
show("bulb2 creates the rule", "2001", call("Cbulb2", "POST", "/bulb2", {"m2m:acp": {"rn": "acp-bulb2", "pv": {"acr": [{"acor": ["Cbulb2"], "acop": 63}, {"acor": [U], "acop": 35}]}, "pvs": {"acr": [{"acor": ["Cbulb2"], "acop": 63}]}}}, 1)[0])
for c in ("control", "status"):
    show(f"bulb2 protects {c}", "2004", call("Cbulb2", "PUT", f"/bulb2/{c}", {"m2m:cnt": {"acpi": ["Mobius/bulb2/acp-bulb2"]}})[0])
show("intruder tries to switch bulb2 on", "4103", send(X, "/bulb2/control", "on")); time.sleep(0.5)
show("bulb2 stayed off", "off", bulbs[1].state)
show("intruder no longer finds bulb2", 2, len(find(X, "light")), str(find(X, "light")))
show("user app still controls bulb2", "2001", send(U, "/bulb2/control", "on")); time.sleep(1)
show("bulb2 is on", "on", bulbs[1].state)
print(f"{good} of {total} as expected")
P
