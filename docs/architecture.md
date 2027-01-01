# Architecture

![Architecture](figures/architecture.png)

## Parts

| Part | Runs on | Job |
|---|---|---|
| ESP32-S3 (`sensor01`) | Board | Reads a DHT22 on GPIO 4 and a DHT11 on GPIO 5. Sends over MQTT with mutual TLS |
| [`sim_node.py`](../gateway/sim_node.py) (`sensor02b`) | Gateway | Simulated second node with its own certificate |
| [`relay.py`](../laptop/relay.py) | Laptop | Passes encrypted bytes from the hotspot to the gateway. It holds no keys |
| Mosquitto | Gateway | Checks certificates, the revocation list and the topic rules |
| [`bridge.py`](../gateway/bridge.py) | Gateway | Checks each reading and stores it in Mobius |
| nginx | Gateway, container | Front door of Mobius. Ties the app name to the certificate |
| Mobius 3.0.1 | Gateway, container | oneM2M platform on SQLite with access policies |
| [`live_dashboard.py`](../gateway/live_dashboard.py) | Gateway | Applies the detection rules and serves the live state |
| [`logshipper.py`](../monitoring/logshipper.py) | Gateway | Turns log lines into security events on MQTT |
| Node-RED, InfluxDB, Grafana | Gateway, containers | Alert rules, storage and charts |
| [`scada/start.py`](../scada/start.py) | Laptop | Main dashboard. Reads the live state through an SSH tunnel |

## Path of a reading

1. The ESP32 reads both sensors every 5 seconds.
2. It connects through the laptop hotspot and the relay to Mosquitto with its own certificate.
3. Mosquitto accepts it only on `campus/sensor01/telemetry`.
4. The bridge checks that temperature is between -10 and 60 °C, that no field is missing and that the types are right. It stores at most one reading a second for each device.
5. The bridge sends the reading to nginx on port 8443 with its own certificate.
6. nginx compares the certificate name with the `X-M2M-Origin` header and passes the request to Mobius.
7. Mobius checks its access policy and stores the reading.

## Ports

| Port | Where | Service | Who can reach it |
|---|---|---|---|
| 22 | Gateway | SSH, keys only | Admin laptop |
| 8883 | Gateway | MQTT with mutual TLS | Admin laptop, containers |
| 8443 | Gateway | Mobius through nginx with mutual TLS | Admin laptop |
| 8090 | Gateway | Live dashboard | Through an SSH tunnel. Direct visits get 403 |
| 1880 | Gateway | Node-RED, own login | Admin laptop, containers |
| 3000 | Gateway | Grafana, own login | Admin laptop |
| 8086 | Gateway | InfluxDB | Only the gateway itself |
| 7579 | Container network | Mobius | Only nginx |
| 18883, 18443 | Laptop | Relay to 8883 and 8443 | Devices on the hotspot |
| 8095 | Laptop | Main dashboard | Only the laptop |
| 8096, 8097 | Laptop | Grafana and Node-RED inside the dashboard | Only the laptop |
| 8098 | Laptop | Phone remote, off until you open it | Devices on the hotspot |

The access column describes the gateway after [`harden.sh`](../gateway/harden.sh).

## Detection rules

| Rule | Limit | Where |
|---|---|---|
| Impossible reading | Outside -10 to 60 °C | Live dashboard |
| Sensors disagree | More than 6 °C apart | Live dashboard |
| Message flood | More than 10 messages in 10 seconds | Live dashboard |
| Failed sign-ins | 5 in 60 seconds | Node-RED |
| Unusual message rate | z-score of 3 or more | Node-RED |

The live dashboard also raises an alert for a missing or revoked certificate, a denied topic, a false app name and a changed access policy.

## More figures

[Four layers](figures/four_layers.png) · [Domain model](figures/domain_model.png) · [Data flow diagram](figures/data_flow_diagram.png) · [Attack tree](figures/attack_tree.png) · [Wired board](figures/photo_board_wired.jpg)
