# Security

## Controls

| Control | Status | Code | Proof |
|---|---|---|---|
| M1 Identity for every device | Met | [firmware](../firmware/shadowhunter_sensor/shadowhunter_sensor.ino), [provision.py](../laptop/provision.py) | [Broker checks](../evidence/results/final_broker_checks.txt) |
| M2 Mutual TLS | Met | [mosquitto.conf.example](../gateway/mosquitto.conf.example) | [Broker checks](../evidence/results/final_broker_checks.txt) |
| M3 Topic rules | Met | [mosquitto_acl.example](../gateway/mosquitto_acl.example) | [Broker checks](../evidence/results/final_broker_checks.txt) |
| M4 Signed updates | Partly | [updater.py](../gateway/updater.py), [update.h](../firmware/shadowhunter_sensor/update.h) | [Signed settings, simulated node](../evidence/results/lab3_signed_settings_mqtt_SIMULATED.txt) |
| M5 Hardened gateway | Met | [harden.sh](../gateway/harden.sh) | [Summary](../evidence/verification.md) |
| M6 Roles | Partly | [harden.sh](../gateway/harden.sh), [live_dashboard.py](../gateway/live_dashboard.py) | In the course submission |
| M7 oneM2M access policies | Met | [setup_mobius.py](../gateway/setup_mobius.py) | [Access tests](../evidence/results/final_mobius_access_tests.txt) |
| M8 App name tied to certificate | Met | [onem2m-tls.conf](../gateway/mobius/nginx/onem2m-tls.conf) | [Access tests](../evidence/results/final_mobius_access_tests.txt) |
| M9 Threat model | Partly | [Data flow](figures/data_flow_diagram.png), [attack tree](figures/attack_tree.png) | In the course report |
| M10 Detection | Met | [live_dashboard.py](../gateway/live_dashboard.py), [flows.json](../monitoring/flows.json) | [Attack times](../evidence/results/lab7_attack_times.txt), [second run](../evidence/results/lab7_attack_times_second_run.txt) |
| M11 Response | Met | [revoke_demo.sh](../gateway/revoke_demo.sh) | In the course submission |
| M12 Data kept 30 days | Partly | [retention.py](../gateway/retention.py), [finish.sh](../gateway/finish.sh) | [Summary](../evidence/verification.md) |

What is missing from the four partly met controls:

- **M4:** tested on the simulated node only. Firmware updates were not run on the board.
- **M6:** the gateway has one administrator account and the dashboard has no roles.
- **M9:** four revised risk scores wait for a group review.
- **M12:** the InfluxDB expiry is set but not tested.

## Remaining risks

The numbers are likelihood times impact on a 5 by 5 scale.

| Threat | Rating | Reason |
|---|---|---|
| TH-12 Changed or old firmware | 12 Medium | The firmware update code was not tested on the board |
| TH-06 Stolen keys | 10 Medium | The certificate authority key is on the gateway and is not encrypted |
| TH-09 Message flood | 9 Low | The flood is detected but not blocked |
| TH-18 Untraceable admin change | 9 Low | One administrator account |
| TH-05 Exposed service | 8 Low | 155 system packages needed updates on 31 December 2026 |
| TH-07 Old reading | 6 Low | A repeated reading with valid fields is accepted |

Other limits:

- The board's key is in normal flash memory. A product would use flash encryption and secure boot.
- The board checks the gateway's name and certificate authority but not the certificate dates.
- The phone remote uses plain HTTP inside the hotspot. Its commands are signed.
- An older simulated `sensor01` certificate is still valid on the testbed.

## Secrets

Never commit `.env`, private keys, certificates, `conf.json` or the signing key. [`.gitignore`](../.gitignore) excludes them and the automatic checks scan every push for secrets.

`gateway/update_key.pub` and `update_key.h` hold a public key. It can only check signatures. Replace both with your own key.
