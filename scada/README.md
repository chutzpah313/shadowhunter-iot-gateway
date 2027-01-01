# SHADOWHUNTER SCADA dashboard

An industrial control room screen for the project. The drawing shows an example, a small food packing factory where heat and damp can spoil dry stock. It is an illustration. Readings, alarms and counts come from the gateway.

## Start

1. Start the gateway VM and what normally sends data. Do not touch the ESP32.
2. Run `python start.py` in this folder and keep the window open.
3. The page opens at http://127.0.0.1:8095.

The older dashboard on port 8091 is the fallback and may run at the same time. Both use the SSH tunnel on port 18090. This one opens a tunnel only when none is open and closes only its own.

## Pages

| Group | Key | Page | Shows |
|---|---|---|---|
| Monitor | 1 | Overview | Factory in 3D, 2D or both (key V), readings, one health line, the last attack |
| | 2 | Sensors | Temperature, humidity and message rate |
| | 3 | Health | Round gauges and a line diagram of every part. The squares on the lines are the security checks. A square changes when its check stopped or noticed an attack in the last minute. "Not measured" when there is no value |
| Security | 4 | Attacks | Seven attacks: way in, what changed, answer, state now, control and measured time |
| | 5 | Logs | Alarms, gateway lines, readings and service changes in one order. Click a line for all its fields, the raw gateway lines, the check that answered, its limit and the proof. Save as CSV |
| | 6 | Controls | M1 to M12 with their proof. Edit `web/controls.json` when a new test is saved, no rebuild needed |
| Tools | 7, 8 | Grafana, Node-RED | The real tools. You sign in there yourself |

Drag the 3D factory to turn it, use the wheel, pinch or + and - to zoom, and hold Shift while dragging to move. Click a cabinet to open its health. **Reset view** brings it back. Point at a cabinet to see its name. The three lines button or key M hides the menu.

## Live and simulation

- "Live" at the top right means data from the gateway. Click it to switch to "Simulation" and back.
- The page only reads. Real attacks start only from the phone.
- Sensor 2 is simulated, also in live mode, and says so. A sensor that stops sending shows as silent.
- "Stopped" means blocked. "Caught" means not stored. "Noticed" means only an alarm was raised.

## Phone remote

1. Turn on Windows **Mobile hotspot** and join it with the phone.
2. Press **Q** on the page and scan the QR code. Q or Esc closes the view and the phone stays connected. If Windows Firewall asks about Python, allow it for the hotspot's network type.
3. Tap an attack. In live mode it runs a real test on your own gateway. The factory shows it only after the gateway raises the alarm. In the simulation it only plays on the page.

- The remote is off until you press Q. It listens only on the hotspot address, port 8098.
- The QR code holds a new random secret each time. Commands are signed with HMAC-SHA256 and work once. Only the first phone is accepted.
- Wrong topic, fake reading and flood run as simulated Sensor 2. Nothing is ever sent to the ESP32, and the firmware updates cannot be started from here.
- Limit: the remote uses plain HTTP inside the hotspot. HTTPS would close this.

Rebuild: `python build.py path/to/node_modules`. Three.js and qrcode-generator (MIT) and Geist (SIL Open Font License).
