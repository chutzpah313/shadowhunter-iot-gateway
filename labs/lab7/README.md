# Lab 7: Monitoring and incident response

Node-RED, InfluxDB and Grafana watch the gateway. We attacked our own testbed on 18 December 2026, measured the time to detect and revoked a compromised sensor.

Both sensors were simulated in this lab. Mobius was not running yet, so attacks A4 and A5 were not tested on that day.

## Files

| Part | Files |
|---|---|
| Monitoring stack | [`docker-compose.yml`](../../monitoring/docker-compose.yml), [`.env.example`](../../monitoring/.env.example) |
| Gateway events | [`logshipper.py`](../../monitoring/logshipper.py), [`logshipper.service`](../../monitoring/logshipper.service) |
| Node-RED rules | [`flows.json`](../../monitoring/flows.json), [`telemetry-addon.json`](../../monitoring/telemetry-addon.json) |
| Grafana dashboard | [`grp9-soc-dashboard.json`](../../monitoring/grp9-soc-dashboard.json), [first version](first_grafana_dashboard.json) |
| Revocation drill | [`revoke_sensor02.sh`](../../monitoring/revoke_sensor02.sh), [incident log](incident_log.md) |
| Playbook | [Incident response playbook](incident_response_playbook.md) |

## Attacks

| ID | Attack | Detection | Time to detect |
|---|---|---|---|
| A1 | MQTT client without a certificate | `auth-bruteforce` alert | Under 1 s |
| A2 | Publish to another device's topic | Denials panel, no alert rule by design | Under 5 s |
| A3 | Telemetry flood, 1,105 messages a minute against a normal 11.7 | `rate-anomaly` alert, z-score | 55 s |
| A4 | False oneM2M app name | Not tested in this lab | |
| A5 | Access policy changed | Not tested in this lab | |
| A6 | Impossible value, 99.9 °C | `implausible-value` alert | Under 1 s |
| A7 | SSH password guessing | `auth-bruteforce` alert | 1 s |

Five of seven were tested and all five met the target of 60 seconds. A4 and A5 were detected on 31 December by the live dashboard, which is a different system. See [those times](../../evidence/results/lab7_attack_times.txt) and the [check of four against five failures](../../evidence/results/lab7_alert_rule_4_vs_5.txt).

## What we learned

- The statistical rule runs once a minute, so a flood needs up to 60 seconds to show.
- After `sensor02` was revoked, its silence raised the same alert every minute. We changed the rule to alert once for each event.
- Mosquitto logs a denied message with the client ID and not the certificate name. The two names should be the same.

## Correction

Our submitted Lab 7 report said that the UFW firewall was in use. A scan on 23 December showed that it was off. We turned it on in [Lab 4](../lab4/).
