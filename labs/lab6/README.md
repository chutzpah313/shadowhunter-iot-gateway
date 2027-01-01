# Lab 6: Threat modelling

We drew the system as a data flow diagram, asked the STRIDE questions for each element and found 18 threats. The full text is in the milestone and project reports.

- [Data flow diagram](../../docs/figures/data_flow_diagram.png) with four trust boundaries
- [Attack tree](../../docs/figures/attack_tree.png) for TH-03, a false reading stored as `sensor01`
- [Threat Dragon model](threat_dragon_model.json), state of 23 December 2026. Open it with OWASP Threat Dragon

## Trust boundaries

| Boundary | What changes | Check at the crossing |
|---|---|---|
| TB1 Lab room | Anyone in the room can touch the board | None on the board. The room is supervised |
| TB2 Laptop and WiFi | Data travels over radio and through a laptop | TLS from the board to the broker |
| TB3 Gateway | Data enters the machine that makes security decisions | Client certificate, revocation list and topic rules |
| TB4 oneM2M platform | Data enters the store that other apps trust | Certificate tied to the app name, then access rules |

## Risk register

Risk is likelihood times impact, each from 1 to 5. The first score is for the Lab 1 design with no controls. The second is for the system on 31 December 2026. Bands: 1 to 4 Very Low, 5 to 9 Low, 10 to 12 Medium, 15 to 16 High, 20 to 25 Very High.

| ID | Element | STRIDE | Threat | Before | After |
|---|---|---|---|---|---|
| TH-01 | Broker | S, I | A client with no identity reads every reading | 12 Medium | 3 Very Low |
| TH-02 | MQTT traffic | I, T | Someone on the WiFi reads or changes readings | 12 Medium | 3 Very Low |
| TH-03 | Sensor | S, T | A rogue client publishes a false reading as `sensor01` | 16 High | 8 Low |
| TH-04 | Mobius | S, E | An unknown app reads or creates records | 16 High | 8 Low |
| TH-05 | Gateway | E, I | An attacker uses a service that does not need to be open | 16 High | 8 Low * |
| TH-06 | Keys | I, S | Private keys or the authority key are copied | 15 High | 10 Medium |
| TH-07 | Bridge | T | An incomplete, impossible or old reading is stored | 9 Low | 6 Low |
| TH-08 | Logs | R, T | Someone edits logs to hide an attack | 12 Medium | 8 Low |
| TH-09 | Broker | D | A device floods the broker | 12 Medium | 9 Low |
| TH-10 | Data stores | I | Readings show when a room is used | 6 Low | 4 Very Low |
| TH-11 | Data stores | I | Logs and readings are kept too long | 6 Low | 4 Very Low * |
| TH-12 | Firmware | T, E | A changed or old firmware is installed | 12 Medium | 12 Medium |
| TH-13 | Board | I, S | A stolen board gives up its key | 12 Medium | 9 Low |
| TH-14 | Live dashboard | I, E | Anyone opens the page and presses the attack buttons | 12 Medium | 4 Very Low * |
| TH-15 | Mobius | E, T | A stolen super user name changes the access rules | 10 Medium | 8 Low |
| TH-16 | Sensor | T | Someone warms or covers the sensor | 9 Low | 6 Low |
| TH-17 | SSH | S, E | An attacker guesses the password | 15 High | 5 Low * |
| TH-18 | Administrator | R | An admin change cannot be traced | 9 Low | 9 Low |

\* Revised score that waits for a group review.

## What we learned

The cheapest attack is to warm the sensor by hand. Certificates cannot stop it because the message is real and only the value is false. This is why the board has a second sensor. An alert is raised when the two differ by more than 6 °C.
