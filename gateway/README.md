# Gateway

These files run in `~/shadowhunter` on the gateway. See the [setup guide](../docs/setup.md).

| File | Job |
|---|---|
| `start.sh` | Starts Mobius, the bridge, the live dashboard and the simulated node |
| `bridge.py` | Stores valid readings in Mobius |
| `readings.py` | Decides if a reading is complete and believable |
| `cse.py` | Sends one request to Mobius with a client certificate |
| `live_dashboard.py` | Applies the detection rules and serves the live state on port 8090 |
| `health.py` | Read only health checks for the dashboard |
| `sim_node.py` | Simulated second node, `sensor02b` |
| `updater.py` | Checks signed settings before they are used |
| `setup_mobius.py`, `show_mobius.py` | Create and list the oneM2M resources and access rules |
| `retention.py` | Deletes readings older than 30 days |
| `harden.sh` | Measures, hardens and measures the gateway again |
| `finish.sh` | Log rotation and the hourly retention job |
| `revoke_demo.sh` | Revokes `sensor02b` and brings it back with a new key |
| `scan.sh` | Read only security scan |
| `attack_times.py` | Seven attacks with the time to detect each one |
| `test_*.py`, `test_*.sh` | Tests, explained in [Testing](../docs/testing.md) |
| `config_updates/` | Signed settings: valid, changed, fake and old |
| `mobius/` | Containers and nginx configuration for Mobius |
| `web/` | Page served by the live dashboard |
