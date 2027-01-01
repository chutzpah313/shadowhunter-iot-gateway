# Monitoring

| File | Job |
|---|---|
| `docker-compose.yml` | Node-RED, InfluxDB and Grafana |
| `.env.example` | Names of the secrets. Copy it to `.env` and fill in your own |
| `flows.json` | Node-RED alert rules |
| `telemetry-addon.json` | Node-RED flow that stores readings for the charts |
| `grp9-soc-dashboard.json` | Grafana dashboard |
| `logshipper.py`, `logshipper.service` | Turns gateway log lines into security events |
| `mosquitto-additions.conf` | Logging lines for the broker |
| `revoke_sensor02.sh` | Revocation drill for `sensor02` |
| `sim.py` | Simple simulated sensor for testing the alerts |

[Setup step 5](../docs/setup.md#5-gateway-services-and-monitoring) explains the order.
