# Laptop tools

| File | Job |
|---|---|
| `demo.py` | Starts the gateway services and the relay |
| `relay.py` | Passes encrypted traffic from the hotspot to the gateway |
| `provision.py` | Sets up the board over USB. Needs `pip install -r requirements.txt` |
| `make_config.py` | Signs settings for the simulated node |
| `make_update.py` | Signs firmware updates |
| `port_scan.py` | Lists the open ports of your own gateway |
| `read_capture.py` | Shows what a listener can read in two captures |
| `test_lab5a_groups.py` | Tests oneM2M groups on a separate MySQL |
| `screens.mjs` | Takes pictures of the dashboards |

The signing key stays in `~/.shadowhunter` on the laptop and is never in this repository.
