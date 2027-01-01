# Lab 3: Device and communication security

We replaced anonymous plain MQTT with certificates, topic rules and signed settings.

| Part | What we did | Files | Result |
|---|---|---|---|
| Certificates | Own authority and one certificate for each device and service. The ESP32 makes its own key | [Setup, certificates](../../docs/setup.md#2-certificates), [`provision.py`](../../laptop/provision.py) | [12 of 12 broker checks](../../evidence/results/final_broker_checks.txt) |
| Mutual TLS | Port 8883 only, TLS 1.2 or newer, port 1883 closed | [`mosquitto.conf.example`](../../gateway/mosquitto.conf.example) | [Capture comparison](results/capture_compared.txt) |
| Topic rules | A device can write only to its own topic | [`mosquitto_acl.example`](../../gateway/mosquitto_acl.example) | In the broker checks |
| Shared keys | Compared certificate login with a shared key on a separate broker | [`test_psk.sh`](../../gateway/test_psk.sh) | [Comparison](results/psk_comparison.txt) |
| Signed updates | ECDSA P-256 signature and rollback protection | [`updater.py`](../../gateway/updater.py), [`make_config.py`](../../laptop/make_config.py) | [5 of 5 from a folder](../../evidence/results/lab3_signed_config_SIMULATED.txt), [8 of 8 over MQTT](../../evidence/results/lab3_signed_settings_mqtt_SIMULATED.txt) |

## What we learned

- The old capture shows topics and readings. In the new one all 54 packets with data are encrypted.
- A certificate handshake moved 4,940 bytes and a shared key handshake 1,819 bytes. We chose certificates because each device can be revoked on its own.

## Limits

- Signed settings were tested on the simulated `sensor02b`. Signed firmware was not tested on the ESP32.
- The authority key stayed on the gateway. A real system keeps it offline.
- The encrypted capture used a simulated sender.
