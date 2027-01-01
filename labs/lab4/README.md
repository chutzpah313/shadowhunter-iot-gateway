# Lab 4: Gateway hardening

[`harden.sh`](../../gateway/harden.sh) measures the gateway, hardens it and measures it again. We ran it on 31 December 2026.

| Measure | Before | After |
|---|---|---|
| Firewall | Off | On, deny incoming by default |
| Ports open to the admin laptop | 8: 22, 80, 1880, 3000, 8090, 8443, 8883, 25000 | 6: 22, 1880, 3000, 8090, 8443, 8883 |
| Ports open to another address | 8 | 0 |
| SSH with a password | Allowed | Refused |
| SSH as root | Key only | Refused |
| SSH tries for each connection | 6 | 3 |
| Bridge runs as | Administrator | Its own user with no login |
| Accounts with a login shell | 2 | 3, with a new auditor who reads logs only |
| Lynis hardening index | 60 | 63 |
| Lynis warnings and suggestions | 3 and 46 | 3 and 45 |
| Packages with updates | 155 | 155 |

All [9 checks](results/checks.txt) passed. The broker and Mobius tests were repeated afterwards and passed again: [12 of 12](../../evidence/results/lab1_3_broker_checks_after_hardening.txt) and [16 of 16](../../evidence/results/lab5_mobius_access_tests_after_hardening.txt).

More results: [firewall and SSH settings](results/firewall_and_ssh.txt), [blocked addresses](results/firewall_blocks_other_addresses.txt), [Lynis scores](results/lynis_scores.txt).

## What we learned

Docker publishes its ports past UFW. Closing a port in UFW was not enough for Node-RED, Grafana and nginx, so the script also filters Docker's own chain.

## Limits

- The gateway has no internet, so its updates are not installed. This is the main reason the Lynis score rises only a little.
- The administrator is in the `docker` group, which gives the same power as root.
- Node-RED and Grafana use plain HTTP. Only the admin laptop can reach them.
- The laptop carries both admin and sensor traffic, so the firewall cannot tell them apart.
