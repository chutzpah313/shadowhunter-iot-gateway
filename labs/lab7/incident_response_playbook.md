# Incident response playbook

For a compromised or stolen sensor. It follows the phases of NIST SP 800-61. The group names a security officer, a gateway administrator and a platform administrator before each session.

| Phase | Starts when | Actions | Done when |
|---|---|---|---|
| 1. Detect | An alert for rate, value or failed sign-ins, a denied topic or a lost device | Note the time, rule and source. Open an incident log | Alert acknowledged within 5 minutes |
| 2. Analyse | The alert is acknowledged | Match the source with a certificate name. Check the rate, the last reading and if the device is still in the lab. High severity if false data was accepted or a key may be stolen | Identity, device and scope recorded |
| 3. Contain | The identity is known | Transport: revoke the certificate and load the new list in Mosquitto and nginx. Service: remove the device from the topic rules and the access policies. Network: block its address | The device cannot connect and the other sensor still delivers |
| 4. Eradicate | The device is cut off | Destroy the old key. Reflash or retire the board. Look for unknown users, jobs and changed settings. Mark false readings | No unexplained changes |
| 5. Recover | The gateway is clean | Issue a new identity, add it to the rules and watch it for 10 minutes | Data flows with no new alerts |
| 6. Learn | Service is back | Record the times and what slowed the response. Update the rules, the requirements and this page within 7 days | Each action has an owner |

**Safety:** this system moves nothing, so cutting off a sensor is safe. If it ever controls a machine, put the machine in a safe state first.

**Notification:** tell the lab administrator and the lecturer. If personal data was exposed, check the breach notification duty under the PDPA.

Tools: [`revoke_demo.sh`](../../gateway/revoke_demo.sh) and [`revoke_sensor02.sh`](../../monitoring/revoke_sensor02.sh).
