# Lab 5: oneM2M platform security

Mobius 3.0.1 runs behind nginx. nginx checks the client certificate and the app name. Mobius then applies an access policy to each resource.

| Part | Files | Result |
|---|---|---|
| HTTPS with client certificates on port 8443 | [`onem2m-tls.conf`](../../gateway/mobius/nginx/onem2m-tls.conf) | No certificate or a revoked one gives HTTP 400 |
| App name tied to the certificate | [`onem2m-tls.conf`](../../gateway/mobius/nginx/onem2m-tls.conf) | A false name gives HTTP 403 |
| Access policies | [`setup_mobius.py`](../../gateway/setup_mobius.py) | [Resources and rules](results/resources_and_rules.txt) |
| Tests | [`setup_mobius.py`](../../gateway/setup_mobius.py) | [16 of 16](../../evidence/results/final_mobius_access_tests.txt) |
| Alarm when a policy changes | [`setup_mobius.py`](../../gateway/setup_mobius.py) | [Detected in 0.2 seconds or less](../../evidence/results/lab7_attack_times.txt) |

## Who can do what

| App | Allowed |
|---|---|
| Bridge | Create readings |
| Dashboard | Read and discover readings |
| Sensors | Read their own entry |
| Admin | Everything |

## Limits

- We used the SQLite option of Mobius and not MySQL, to stay light on the gateway.
- The admin certificate can act for any app.
- A wrong authority and a wrong server name were tested on the broker but not on port 8443.
- The resource list was saved just before the last three policies were added for the bridge, the dashboard and the `sensor02b` settings.
