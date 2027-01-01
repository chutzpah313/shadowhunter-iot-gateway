# SHADOWHUNTER
IoT security gateway · IIB20804 · Group 9

An ESP32-S3 reads a DHT22 and a DHT11. Mosquitto authenticates the node and checks its topic. The Python bridge validates the payload before writing to Mobius through nginx. A simulated second node supplies repeatable test inputs.

## Review guide
- [Firmware](firmware/shadowhunter_sensor/) handles device identity and telemetry.
- [Gateway](gateway/) contains the bridge, validation, live detection, retention, hardening and revocation scripts, the tests and the Mosquitto, nginx and Mobius configuration.
- [Laptop tools](laptop/) contain the relay, board setup, update signing and port scan.
- [Main dashboard](scada/) shows the factory view, sensors, health, attacks, logs and controls. The [earlier dashboard](dashboard/) is kept as a backup.
- [Monitoring](monitoring/) contains the service configuration and Node-RED flows.
- [Test summary](evidence/verification.md) summarises the saved group runs. [Saved outputs](evidence/results/) hold the main test results. Files with SIMULATED in the name used simulated devices.
- [How to run](docs/how_to_run.md) gives the steps and the known limits.

![Architecture](docs/figures/architecture.png)

More figures: [domain model](docs/figures/domain_model.png), [four layers](docs/figures/four_layers.png), [data flow](docs/figures/data_flow_diagram.png), [attack tree](docs/figures/attack_tree.png) and [the board](docs/figures/photo_board_wired.jpg).

## See the dashboard without the gateway
You need Python 3 and no other packages.
1. Run `python scada/start.py`. It opens http://127.0.0.1:8095.
2. Click **Not live** in the bottom left corner to change to **Simulation**. This data is made up.
3. Press Ctrl+C to stop.

## Limits
- `sensor02b` is a simulated node. The timed attack tests used it.
- Signed settings were tested on the simulated node. Signed firmware has not been tested on the ESP32.
- The bridge still accepts an old or repeated reading if its fields are valid.

## About this copy

This public review copy uses example network settings. Supply your own addresses, identities, certificates and secrets in an isolated lab. The accompanying course submission includes the complete project archive with the screenshots, scans, logs and raw test records. The repository history starts at packaging.

Third party parts: Three.js and qrcode-generator (MIT), Geist and IBM Plex Sans (SIL Open Font License). Claude generated most of the application code, dashboards and test scripts. The course report has the full declaration of AI use.
