# SHADOWHUNTER live demo

The addresses (192.0.2.x) and the user name `labadmin` are examples. Put in your own.

ESP32 with two sensors, mutual TLS to a gateway, Mobius as the oneM2M platform, and live attack detection.

## Path of a reading

1. The ESP32 reads the white DHT22 (GPIO 4) and the blue sensor (GPIO 5) every 5 seconds.
2. It joins the laptop hotspot and connects with its own certificate. Its private key was made on the board and never left it.
3. A relay on the laptop passes the encrypted bytes to the gateway VM. It cannot read them.
4. Mosquitto checks the certificate and allows only the topic `campus/sensor01/telemetry`.
5. The bridge stores each reading in Mobius, through nginx, with its own certificate.
6. The dashboard shows the readings and raises alerts. Node-RED, InfluxDB and Grafana watch the same events.

## Start

1. Connect the laptop to the internet, then turn on Windows **Mobile hotspot** (2.4 GHz, power saving off). The board joins the laptop.
   The iPhone hotspot refused this board in every test, so do not rely on it.
2. Start the gateway VM.
3. Power the ESP32.
4. Run `python scada/start.py`, which opens http://127.0.0.1:8095. This is the main dashboard. Press Phone remote and scan the code to start the seven attacks from a phone. They run on the gateway as the simulated sensor02b. If it fails, run `python dashboard/start.py` (http://127.0.0.1:8091). For the real ESP32, also run `python laptop/demo.py`.

Views at the top of the page:

- **3D view**: the real board model with live messages. Attacks show in red. Drag to turn it, tap the Node-RED or Grafana screen to open it. It needs no internet.
- **Node-RED**: opens inside the page. Sign in once before presenting.
- **Grafana**: opens in a new tab, because Grafana refuses to be shown inside another page. Sign in once before presenting.

Board LED: blue is connecting, green is secure and sending, amber is a sensor problem, red is attack mode.

## Demo steps

| Step | Do this | What should happen |
|---|---|---|
| 1 | Show normal readings | Status is Secure and Mobius counts stored readings |
| 2 | Unknown client button | Broker refuses it, no certificate |
| 3 | Stolen device button | Broker refuses revoked sensor02 |
| 4 | Press BOOT twice | Broker blocks the other device's topic |
| 5 | Press BOOT once | 99.9 C is flagged and is not stored in Mobius |
| 6 | Press BOOT three times | Message flood is detected. Hold BOOT to stop |
| 7 | Warm one sensor with your hand or breath | Sensors disagree, if they differ by more than 6 C |
| 8 | Fake app identity button | nginx refuses it, the certificate does not match the name |
| 9 | Access rule change button | Mobius reports the change, then the rules are put back |
| 10 | Live revoke, see below | sensor02b is cut off, then returns with a new key. sensor01 reconnects and carries on |

Step 10 runs in PowerShell. It asks for the gateway user's sudo password:
`ssh -t -i $env:USERPROFILE\.ssh\shadowhunter_vm labadmin@192.0.2.10 shadowhunter/revoke_demo.sh`
It waits for Enter before each change. Each run permanently revokes one sensor02b certificate and makes a new one.

## Limits to be honest about

- sensor02b is simulated on the VM. It has its own certificate and its own place in Mobius, but there is no second board.
- Readings without a time are not stored. The board gets the time from the internet, so the hotspot needs internet.
- The relay and hotspot stand in for a gateway on the same network as the sensors.
- The board's key is in normal flash memory. A real product would turn on flash encryption and secure boot.
- The board checks the gateway's name and CA but not the certificate dates.
- Mobius uses its SQLite option, not MySQL, to stay light on the VM. SQLite does not support oneM2M groups.
- The older simulated sensor01 certificate on the VM is still valid.

## Folders

- `firmware/` ESP32 program
- `laptop/` relay, board setup tool and demo starter
- `gateway/` dashboard, bridge, Mobius setup and tests. The copy that runs is in `~/shadowhunter` on the VM

## Added on 31 December 2026
- **Signed settings (simulated sensor):** `python laptop/make_config.py 4` signs new settings, copy `gateway/config_updates` to the VM, then run `python3 test_updates.py` there. Use a version newer than the one on the node.
- **Hardened gateway:** `gateway/harden.sh`, undo with `./harden.sh undo`. Connect with `ssh -i ~/.ssh/shadowhunter_vm labadmin@192.0.2.10`. Passwords no longer work over SSH, and only this laptop can connect.
- **Bridge:** now a system service. See its log with `journalctl -u bridge`. If bridge.py changes, copy it to /opt/bridge and restart the service.
- **Tests on the VM:** test_broker.py, setup_mobius.py, attack_times.py, test_alert_rule.py, test_psk.sh, test_lab5a.sh.
- **ESP32:** the timed tests of 31 December used the simulated sensor02b. The board was connected again at 15:41 for the last dashboard tests.
- **Proof:** see `evidence/verification.md` and `evidence/results/`.
- **Lab 5A groups:** `laptop/test_lab5a_groups.py` needs a folder with a copy of the Mobius program in `app` (from the VM, without conf.json and conf.seal.json). It starts its own MySQL and stops it at the end.
- **Dashboard login:** the live dashboard on port 8090 answers only through SSH. `dashboard/start.py` signs in with the SSH key by itself.
- **Retention:** `gateway/retention.py` runs every hour, logs are rotated daily, both keep 30 days. Installed by `gateway/finish.sh`, undo with `./finish.sh undo`.
- **Signed settings now travel over MQTT:** `python3 test_updates.py` on the VM. It replaces the folder method above.
