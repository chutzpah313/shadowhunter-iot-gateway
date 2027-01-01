"""Sensor simulator for Lab 7 (grp9). Usage: python3 sim.py <device> [interval_s] [duration_s] [fixed_temp]"""
import json, os, random, sys, time
import paho.mqtt.client as mqtt
dev = sys.argv[1]; interval = float(sys.argv[2]) if len(sys.argv) > 2 else 5
dur = float(sys.argv[3]) if len(sys.argv) > 3 else 0; temp = sys.argv[4] if len(sys.argv) > 4 else None
P = os.path.expanduser("~/pki/")
c = mqtt.Client(client_id=f"{dev}-{os.getpid()}")
c.tls_set(ca_certs=P + "ca.crt", certfile=P + dev + ".crt", keyfile=P + dev + ".key")
c.connect("gw.grp9.lab", 8883); c.loop_start()
end = time.time() + dur if dur else None
while end is None or time.time() < end:
    t = float(temp) if temp else round(random.gauss(27, 0.5), 1)
    p = {"device": dev, "temp": t, "humidity": round(random.gauss(60, 2), 1), "ts": time.time()}
    c.publish(f"campus/{dev}/telemetry", json.dumps(p), qos=1); time.sleep(interval)
