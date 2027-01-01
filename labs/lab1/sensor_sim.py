import json
import random
import subprocess
import sys
import time

device = sys.argv[1]
publisher = "mosquitto_pub"

while True:
    reading = {
        "device": device,
        "temp": round(random.uniform(24, 32), 1),
        "hum": random.randint(50, 80),
        "ts": int(time.time()),
    }
    payload = json.dumps(reading)
    subprocess.run(
        [publisher, "-h", "192.0.2.10", "-t",
         f"campus/{device}/telemetry", "-q", "1", "-m", payload],
        check=True,
    )
    print(payload, flush=True)
    time.sleep(5)
