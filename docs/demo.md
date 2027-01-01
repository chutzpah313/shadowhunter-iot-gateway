# Demo

Use this after the [setup](setup.md). Run the attacks only on your own testbed.

## Start

1. Turn on Windows **Mobile hotspot** at 2.4 GHz with power saving off. The laptop also needs internet, because the board gets the time from it.
2. Start the gateway VM and power the ESP32.
3. Run `python laptop/demo.py` and keep the window open. It starts the gateway services and the relay. It also opens the address of the backup dashboard, which you can close.
4. Run `python scada/start.py`. The main dashboard opens at http://127.0.0.1:8095.
5. Sign in to Grafana and Node-RED once inside the dashboard.

If the main dashboard fails, run `python dashboard/start.py` and open http://127.0.0.1:8091.

## Attacks from the phone

Press **Q** on the dashboard and scan the code. Each button runs a real test on the gateway.

| Button | What should happen |
|---|---|
| Unknown client | The broker refuses it because it has no certificate |
| Stolen certificate | The broker refuses the revoked `sensor02` |
| Wrong topic | The broker blocks a write to another device's topic |
| Fake reading | 99.9 °C is flagged and is not stored |
| Message flood | An alert is raised. The broker does not block the flood |
| Fake app | nginx refuses it because the certificate does not match the name |
| Access rule change | The change is reported and then put back |

Wrong topic, fake reading and flood use the simulated `sensor02b`. The phone never sends anything to the ESP32.

## Attacks from the board

| BOOT button | What the board does |
|---|---|
| 1 press | Sends three impossible readings of 99.9 °C |
| 2 presses | Writes to another device's topic |
| 3 presses | Floods the broker for 30 seconds |
| Hold for 1 second | Stops and returns to normal |

Warm one sensor with your hand to make the two sensors disagree. The alert needs a difference of more than 6 °C.

LED colours: blue is connecting, green is secure and sending, amber is a sensor problem, red is attack mode.

## Revoke a stolen device

Run this from the laptop. It asks for the gateway user's sudo password and waits for Enter before each change.

```powershell
ssh -t -i $env:USERPROFILE\.ssh\shadowhunter_vm labadmin@192.0.2.10 shadowhunter/revoke_demo.sh
```

`sensor02b` is cut off and then returns with a new key. `sensor01` reconnects and carries on. Each run permanently revokes one `sensor02b` certificate.
