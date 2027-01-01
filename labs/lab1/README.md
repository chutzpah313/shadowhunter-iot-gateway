# Lab 1: Insecure baseline

We built the testbed without security and recorded what an attacker could do. Two simulated sensors sent plain MQTT to Mosquitto. A bridge wrote the readings to Mobius on MySQL.

## Findings

| ID | Finding | State on 31 December 2026 | Fixed in |
|---|---|---|---|
| F1 | An anonymous client subscribed to `#` and received every reading | Refused. The broker asks for a client certificate | [Lab 3](../lab3/) |
| F2 | Topics and readings were readable on port 1883 | TLS on 8883 and port 1883 is closed | [Lab 3](../lab3/) |
| F3 | An anonymous client posed as `sensor01` and a false 99.9 °C was stored | Refused by certificate and topic rule. The bridge rejects 99.9 °C | [Lab 3](../lab3/), [Lab 5](../lab5/) |
| F4 | An unknown app read and created records in Mobius (2000 and 2001) | Denied with code 4107 | [Lab 5](../lab5/) |
| F5 | Eight TCP ports were open to the lab network | Six ports and only for the admin laptop | [Lab 4](../lab4/) |
| F6 | The database password was in the Mobius settings file | SQLite has no password and the settings file is owner only | [Lab 5](../lab5/) |
| F7 | A reading with no time was stored | Refused. An old reading with a valid time is still accepted | Partly fixed |

We kept the packet capture for F2 and the port scan for F5. The other five come from our proposal notes.

## Open ports on 10 November 2026

| Port | Service |
|---|---|
| 22 | SSH |
| 80 | Apache |
| 1883 | Mosquitto without TLS |
| 10250, 10257, 10259, 16443, 25000 | MicroK8s |

## What a listener could read

```
topic    campus/sensor02/telemetry
message  {"device": "sensor02", "temp": 30.1, "hum": 50, "ts": 1794243135}
```

The [Lab 3 comparison](../lab3/results/capture_compared.txt) shows this capture next to the encrypted one. The tool is [`read_capture.py`](../../laptop/read_capture.py).

The insecure scripts and broker settings of this lab were replaced in Lab 3 and are not included here.
