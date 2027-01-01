"""Lab 5A groups on MySQL. Uses a separate Mobius copy and a separate, empty MySQL server.
Both listen only on this laptop and stop at the end. The MySQL84 service and the project's Mobius are not touched.
Usage: python test_lab5a_groups.py WORK_FOLDER   (WORK_FOLDER/app holds the Mobius program without conf.json)"""
import http.client, json, os, shutil, subprocess, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

W = Path(sys.argv[1]).resolve(); APP = W / "app"; BIN = Path(r"D:\IoT\MySQL\bin"); DB, WEB = 13306, 17579
data = W / "mysql"; started = []

def call(who, method, path, body=None, ty=None):
    h = {"X-M2M-Origin": who, "X-M2M-RI": uuid.uuid4().hex, "X-M2M-RVI": "3", "Accept": "application/json"}
    if body: h["Content-Type"] = "application/json" + (f";ty={ty}" if ty else "")
    c = http.client.HTTPConnection("127.0.0.1", WEB, timeout=10)
    c.request(method, "/Mobius" + path, json.dumps(body) if body else None, h)
    r = c.getresponse(); raw = r.read()
    try: raw = json.loads(raw)
    except ValueError: pass
    return r.getheader("X-M2M-RSC"), raw

good = total = 0
def show(name, want, got, extra=""):
    global good, total
    total += 1; good += want == got
    print(f"{'ok   ' if want == got else 'WRONG'} {name:<56}{got} {extra}", flush=True)

class Bulb:
    def __init__(self, name, port):
        self.name, self.state, bulb = name, "off", self
        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
                self.send_response(200); self.send_header("X-M2M-RSC", "2000"); self.send_header("Content-Length", "0"); self.end_headers()
                cin = body.get("m2m:sgn", {}).get("nev", {}).get("rep", {}).get("m2m:cin")
                if cin and cin["con"] in ("on", "off"):
                    bulb.state = cin["con"]; call("C" + name, "POST", f"/{name}/status", {"m2m:cin": {"con": bulb.state}}, 4)
            def log_message(self, *a): pass
        threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever, daemon=True).start()
        me, url = "C" + name, f"http://127.0.0.1:{port}/notify"
        r = [call(me, "POST", "", {"m2m:ae": {"rn": name, "api": "Nlightbulb", "rr": True, "poa": [url], "srv": ["3"]}}, 2)[0]]
        for c in ("status", "control"): r.append(call(me, "POST", f"/{name}", {"m2m:cnt": {"rn": c, "lbl": [c, "light"]}}, 3)[0])
        r.append(call(me, "POST", f"/{name}/status", {"m2m:cin": {"con": "off"}}, 4)[0])
        r.append(call(me, "POST", f"/{name}/control", {"m2m:sub": {"rn": "sub-ctrl", "nu": [url], "nct": 1, "enc": {"net": [3]}}}, 23)[0])
        show(f"{name} registers (5 creations)", "2001 " * 5, " ".join(map(str, r)) + " ")

def start_everything():
    if data.exists(): shutil.rmtree(data)
    (W / "tmp").mkdir(exist_ok=True); (APP / "log").mkdir(exist_ok=True)
    subprocess.run([BIN / "mysqld", "--no-defaults", "--initialize-insecure", f"--datadir={data}", f"--log-error={W / 'init.log'}"], check=True)
    started.append(subprocess.Popen([BIN / "mysqld", "--no-defaults", f"--datadir={data}", f"--port={DB}", "--bind-address=127.0.0.1", "--mysqlx=OFF",
        f"--tmpdir={W / 'tmp'}", f"--log-error={W / 'mysqld.log'}", f"--pid-file={W / 'mysqld.pid'}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    sql = [BIN / "mysql", "--no-defaults", "-h127.0.0.1", f"-P{DB}", "-uroot"]
    for _ in range(60):
        if subprocess.run(sql + ["-e", "select 1"], capture_output=True).returncode == 0: break
        time.sleep(0.5)
    subprocess.run(sql + ["-e", "create database mobiusdb"], check=True)
    with open(APP / "mobius/db/mobiusdb.sql", "rb") as f: subprocess.run(sql + ["mobiusdb"], stdin=f, check=True)
    my = APP / "mobius/db/mysql.js"; my.write_text(my.read_text("utf-8").replace("'localhost'", "'127.0.0.1'").replace("PORT = 3306", f"PORT = {DB}"), "utf-8")
    (APP / "only_here.js").write_text("""const net=require('net'),old=net.Server.prototype.listen;
net.Server.prototype.listen=function(p,...a){if(typeof p==='object'&&p!==null)return old.call(this,{...p,host:'127.0.0.1'},...a);
const cb=a.find(x=>typeof x==='function');return old.call(this,{port:Number(p)||0,host:'127.0.0.1'},...(cb?[cb]:[]));};""")
    (APP / "lab_conf.js").write_text(f"""const fs=require('fs');const c={{db:'mysql',dbpass:'',cseBase:'Mobius',cseId:'/Mobius2',spId:'//lab5a',
superUser:'S'+require('crypto').randomBytes(12).toString('hex'),csebaseport:'{WEB}'}};
fs.writeFileSync('conf.json',JSON.stringify(c));require('./mobius/conf_seal').seal(require('path').resolve('conf.json'),c);""")
    subprocess.run(["node", "lab_conf.js"], cwd=APP, check=True)
    started.append(subprocess.Popen(["node", "--require", "./only_here.js", "mobius.js", "mysql"], cwd=APP,
        stdout=open(W / "mobius.log", "wb"), stderr=subprocess.STDOUT))
    for _ in range(60):
        try:
            if call("CuserApp", "GET", "")[0]: return
        except OSError: pass
        time.sleep(0.5)
    raise SystemExit("Mobius did not start, see mobius.log")

try:
    start_everything()
    print("Lab 5A groups, simulated bulbs, separate Mobius 3.0.1 on MySQL 8.4", time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
    bulbs = [Bulb("bulb1", 17001), Bulb("bulb2", 17002)]; U = "CuserApp"; X = "Cintruder"
    states = lambda: " ".join(b.state for b in bulbs)
    show("user app registers", "2001", call(U, "POST", "", {"m2m:ae": {"rn": "userApp", "api": "NuserApp", "rr": False, "srv": ["3"]}}, 2)[0])
    for g, mt, tail in (("grpStatus", 3, "status"), ("grpControl", 3, "control"), ("grpLatest", 0, "status/la")):
        r = call(U, "POST", "/userApp", {"m2m:grp": {"rn": g, "mt": mt, "mnm": 5, "mid": [f"Mobius/{b.name}/{tail}" for b in bulbs]}}, 9)
        show(f"creates group {g}", "2001", r[0], "" if r[0] == "2001" else str(r[1])[:150])
    def fan(who, method, g, body=None, ty=None):
        rsc, b = call(who, method, f"/userApp/{g}/fopt", body, ty)
        return rsc, ((b.get("m2m:agr") or {}).get("m2m:rsp") or []) if isinstance(b, dict) else []
    codes = lambda rs: " ".join(str(x.get("rsc")) for x in rs)
    cons = lambda rs: " ".join(str((x.get("pc") or {}).get("m2m:cin", {}).get("con")) for x in rs)
    send = lambda who, v: fan(who, "POST", "grpControl", {"m2m:cin": {"con": v}}, 4)
    show("one request reads both status containers", "2000 2000", codes(fan(U, "GET", "grpStatus")[1]))
    show("one request reads both latest values", "off off", cons(fan(U, "GET", "grpLatest")[1]))
    show("one group command switches all on", "2001 2001", codes(send(U, "on")[1])); time.sleep(1)
    show("both bulbs are on", "on on", states())
    show("latest values through the group", "on on", cons(fan(U, "GET", "grpLatest")[1]))
    print("\nAfter bulb2 adds its access rule")
    show("bulb2 creates the rule", "2001", call("Cbulb2", "POST", "/bulb2", {"m2m:acp": {"rn": "acp-bulb2", "pv": {"acr": [{"acor": ["Cbulb2"], "acop": 63}, {"acor": [U], "acop": 35}]}, "pvs": {"acr": [{"acor": ["Cbulb2"], "acop": 63}]}}}, 1)[0])
    for c in ("control", "status"): show(f"bulb2 protects {c}", "2004", call("Cbulb2", "PUT", f"/bulb2/{c}", {"m2m:cnt": {"acpi": ["Mobius/bulb2/acp-bulb2"]}})[0])
    show("intruder tries to switch bulb2 off directly", "4103", call(X, "POST", "/bulb2/control", {"m2m:cin": {"con": "off"}}, 4)[0])
    show("user app group command still reaches both", "2001 2001", codes(send(U, "off")[1])); time.sleep(1)
    show("both bulbs are off", "off off", states())
    rsc, rs = send(X, "on"); time.sleep(1)
    print(f"note  intruder sends the group command: answer {rsc}, members [{codes(rs)}], bulbs now: {states()}")
    show("bulb2 stayed off when the intruder used the group", "off", bulbs[1].state)
    print(f"{good} of {total} as expected")
finally:
    for p in reversed(started):
        if p.args[0] == "node": subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        else:
            subprocess.run([BIN / "mysqladmin", "--no-defaults", "-h127.0.0.1", f"-P{DB}", "-uroot", "shutdown"], capture_output=True)
            try: p.wait(20)
            except subprocess.TimeoutExpired: subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
