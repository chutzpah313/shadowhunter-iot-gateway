# SHADOWHUNTER dashboard

One page for the whole project: live readings, alerts, Node-RED and Grafana, with a phone remote. It works without internet.

## Start

1. Turn on Windows **Mobile hotspot**. The ESP32 and the phone remote both need it.
2. Start the gateway VM and `laptop/demo.py` for live data. Without them, press **Show demo data**.
3. Run this and keep the window open:

   `python dashboard/start.py`

4. The dashboard opens at http://127.0.0.1:8091. Sign in to Grafana and Node-RED once inside their pages.
5. Press **Phone remote** and scan the QR code. If Windows Firewall asks about Python, allow it for the network type your hotspot uses.

## Pages

| Key | Page | Shows |
|---|---|---|
| 1 | Live | 3D model or flat map and the readings. M switches between model and map |
| 2 | Sensors | Three sensors, with charts of the last 3 minutes |
| 3 | Alerts | What the gateway refused or flagged, and its log |
| 4 | System | Every part of the setup and whether it runs |
| 5 | Grafana | Your SOC dashboard |
| 6 | Node-RED | Your Lab 7 flow. It opens the tab with the flow instead of the empty "Flow 1" |

## Live and demo data

- Live data comes from the live dashboard on the VM (port 8090). Attacks start only from the phone remote. A button there starts the real test on your own gateway. The page shows the attack only after the gateway raises its alert.
- Wrong topic, impossible reading and message flood come from the board. They start over USB if the board is plugged into this laptop. Otherwise press BOOT as the phone tells you.
- Demo data is made inside the page and is always labelled "Demo data, not real".
- `sensor02b` is a simulated sensor, also in live mode.

## Security

- The dashboard, Grafana and Node-RED pages open only on this laptop (127.0.0.1). Only the phone remote listens on the hotspot.
- Nothing on the VM was changed. Grafana forbids other pages from framing it. `tool_proxy.py` runs on the laptop and allows only this dashboard to do it. It also makes Node-RED open the tab with your flow. It never saves or deploys anything.
- You still sign in to Grafana and Node-RED. No password is stored in these files.
- The QR code holds a random secret that changes at every start. The phone signs each command with HMAC-SHA256, and a changed or repeated command is refused. Only the first phone is accepted.
- Limit to be honest about: the remote uses plain HTTP inside the hotspot. Someone who can change traffic on the hotspot could change the remote page itself. HTTPS would close this.

Three.js, qrcode-generator (MIT) and IBM Plex Sans (SIL Open Font License).
