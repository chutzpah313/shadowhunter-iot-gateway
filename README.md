# SHADOWHUNTER

[![Checks](https://github.com/chutzpah313/shadowhunter-iot-gateway/actions/workflows/checks.yml/badge.svg)](https://github.com/chutzpah313/shadowhunter-iot-gateway/actions/workflows/checks.yml)

An IoT security gateway that checks every device, every message and every app before sensor data is stored.

Medium size factories use many connected sensors but cannot run a large security team. SHADOWHUNTER puts one hardened gateway between the sensors and the data platform. It refuses unknown clients, drops impossible readings and shows an attack on a live dashboard.

Built by Group 9 for the IIB20804 IoT Application Security mini project. It is a lab testbed, not a finished product.

![The dashboard in Simulation mode while an unknown client is refused](docs/figures/dashboard_simulation.png)

*The dashboard in Simulation mode. The readings in this picture are made up.*

## How it works

![Architecture](docs/figures/architecture.png)

1. An ESP32-S3 reads two sensors and sends the values over MQTT with its own certificate.
2. Mosquitto checks the certificate and allows only that device's topic.
3. The Python bridge checks the values and writes them to Mobius, a oneM2M platform, through nginx.
4. nginx checks that the app's certificate matches the name it claims. Mobius then applies the access rules.
5. Node-RED, InfluxDB, Grafana and the live dashboard watch the events and raise alerts.

[Architecture](docs/architecture.md) explains each part, the ports and the trust boundaries.

## Results

Measured on our own testbed on 31 December 2026.

| Test | Result |
|---|---|
| Broker identity and topic checks | 12 of 12 passed |
| Mobius access tests | 16 of 16 passed |
| Attacks detected | 7 of 7 within 0.4 seconds, in two runs |
| Signed settings over MQTT, simulated node | 8 of 8 passed |
| Gateway hardening checks | 9 of 9 passed |
| Ports open to the admin laptop | 8 before, 6 after |
| Ports open to another address | 8 before, 0 after |
| Lynis hardening index | 60 before, 63 after |

The timed attacks came from a simulated node. See the [test summary](evidence/verification.md) and the [saved outputs](evidence/results/).

## Security controls

| Layer | Control |
|---|---|
| Device | Private key made on the ESP32, one certificate for each device |
| Transport | Mutual TLS only, plain MQTT closed |
| Broker | One topic rule for each certificate |
| Data | Range, type and completeness checks before storage |
| Platform | App name tied to the certificate, oneM2M access policies |
| Updates | ECDSA P-256 signatures with rollback protection |
| Server | Default deny firewall, SSH keys only, separate service user, auditor account |
| Detection | Live rules, Node-RED alerts, Grafana dashboard |
| Response | Certificate revocation and recovery script |
| Privacy | Readings and logs deleted after 30 days |

Eight of the twelve planned controls are met and four are partly met. [Security](docs/security.md) lists all twelve with the code, the proof and what is missing.

## Try the dashboard

You need Python 3 and a browser. No gateway and no extra packages.

```bash
git clone https://github.com/chutzpah313/shadowhunter-iot-gateway.git
cd shadowhunter-iot-gateway
python scada/start.py
```

The page opens at http://127.0.0.1:8095. Click **Not live** in the bottom left corner to change to **Simulation**. Open **Attacks** and press **Replay on the factory**. Press Ctrl+C in the terminal to stop.

To build the real testbed, follow the [setup guide](docs/setup.md).

## Repository

| Folder | Contents |
|---|---|
| [`firmware/`](firmware/) | ESP32-S3 program |
| [`gateway/`](gateway/) | Bridge, validation, live detection, hardening, revocation, retention and tests |
| [`laptop/`](laptop/) | Relay, board setup, signing tools and port scan |
| [`monitoring/`](monitoring/) | Node-RED, InfluxDB, Grafana and the log shipper |
| [`scada/`](scada/) | Main dashboard |
| [`dashboard/`](dashboard/) | Earlier dashboard, kept as a backup |
| [`labs/`](labs/) | Course labs 1 to 7 with what was done, results and limits |
| [`evidence/`](evidence/) | Test summary and saved outputs |
| [`docs/`](docs/) | Guides and figures |

## Documentation

| Page | Read it to |
|---|---|
| [Architecture](docs/architecture.md) | Understand the parts, ports and data path |
| [Setup](docs/setup.md) | Build the testbed |
| [Demo](docs/demo.md) | Run the attacks and the revocation drill |
| [Security](docs/security.md) | See the controls, proof and remaining risks |
| [Testing](docs/testing.md) | Know what each test needs and changes |
| [Course labs](labs/README.md) | Follow the work from the insecure baseline to the final system |

## Known limits

- `sensor02b` is a simulated node. There is one real board.
- Signed settings were tested on the simulated node. Signed firmware has not been tested on the ESP32.
- The bridge still accepts an old or repeated reading if its fields are valid.
- The certificate authority key is on the gateway. This is accepted for the lab only.
- The gateway has one administrator account.

## About this copy

This public copy uses example addresses (192.0.2.x) and the example user `labadmin`. It holds no passwords, private keys or certificates. The course submission includes the complete archive with the screenshots, scans, logs and raw test records. The repository history starts at packaging.

Run the attack scripts only on equipment you own.

## Credits

- Mobius by IoTKETI is the oneM2M platform. It is not included here.
- Three.js and qrcode-generator, MIT licence.
- Geist and IBM Plex Sans, SIL Open Font License.
- Claude generated most of the application code, dashboards and test scripts. The course report has the full declaration of AI use.
