# Incident log IR-SH-001

Response drill of 18 December 2026. Times are in Malaysia time. Scenario: a message flood is traced to `sensor02` and we assume that its private key was stolen. `sensor02` is a simulated sensor.

| Phase | Time | Action | Result |
|---|---|---|---|
| Detect | 15:38:55 | `rate-anomaly` alert for `sensor02`, 1,105 messages a minute. The flood started at 15:38:00 | Detected in 55 s |
| Analyse | 15:38:55 to 15:40:49 | Source found by certificate name and topic. A second alert at 15:39:55 confirmed it | Identity known |
| Contain, transport | 15:40:49 to 15:40:57 | Certificate revoked, revocation list loaded and broker restarted | `sensor02` cut off |
| Contain, service | Not done | Mobius was not running. The topic rules already limited `sensor02` to its own topic | |
| Contain, network | Not done | `sensor02` runs on the gateway, so blocking its address would block the gateway | |
| Verify | 15:41:18 to 15:41:20 | `sensor02` tried to connect and `sensor01` was read | `sensor02` refused and `sensor01` still delivered |
| Recover | 15:41:43 to 15:42:53 | New identity `sensor02b` issued and started | 12 messages a minute |

Detection to containment took 2 min 2 s. Detection to full recovery took 3 min 58 s.

## Lessons

1. The z-score rule runs once a minute. A 10 second window would be faster.
2. A revoked device that goes silent should not raise new alerts.
3. Client IDs should match the certificate names, so the log names the device.
4. A real board needs a safe way to receive a new key.
