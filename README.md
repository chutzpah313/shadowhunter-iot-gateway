# SHADOWHUNTER
IoT security gateway · IIB20804 · Group 9

An ESP32-S3 reads a DHT22 and a DHT11. Mosquitto authenticates the node and checks its topic. The Python bridge validates the payload before writing to Mobius through nginx. A simulated second node supplies repeatable test inputs.

## Review guide
- [Firmware](firmware/shadowhunter_sensor/) handles device identity and telemetry.
- [Gateway](gateway/) contains the bridge, validation, retention logic and Mobius configuration.
- [Monitoring](monitoring/) contains the service configuration and Node-RED flows.
- [Test results](evidence/verification.md) summarise the saved group runs.

This public review copy uses example network settings. Supply your own addresses, identities, certificates and secrets in an isolated lab. The accompanying course submission includes the complete project archive with the dashboards, supporting scripts, screenshots and raw test records. The repository history starts at packaging.
