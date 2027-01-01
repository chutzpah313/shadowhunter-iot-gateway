# Lab 2: Requirements and traceability

Each requirement is linked to a control, a threat and a test. This is the final matrix of 31 December 2026: 9 pass, 11 partial and 1 not met.

- **Pass** means a positive and a negative test were done and saved.
- **Partial** means at least one planned test or part is missing.
- M numbers are our twelve controls, explained in [Security](../../docs/security.md). TH numbers are the threats of [Lab 6](../lab6/).

| Requirement | Controls | Threats | What the tests showed | Status |
|---|---|---|---|---|
| SR-01 Mutual TLS | M1, M2 | TH-01, TH-03 | Valid clients connect. No certificate, a false one, a wrong authority and a wrong name are refused | Pass |
| SR-02 TLS version | M2 | TH-02 | TLS 1.2 and 1.3 work. TLS 1.0 and 1.1 are refused and port 1883 is closed | Pass |
| SR-03 Revocable identity | M1, M11 | TH-03, TH-13 | Revoked certificates are refused. The old simulated `sensor01` certificate still has to be revoked | Pass |
| SR-04 Topic rights | M3 | TH-03 | `sensor02b` cannot read or write other topics. The bridge cannot write as a sensor | Pass |
| SR-05 Key storage | M1, M5 | TH-06 | Keys are owner only. The authority key is still on the gateway and there is no backup test | Partial |
| SR-06 Ports | M5 | TH-05 | Six approved ports answer the laptop. Other addresses are dropped | Pass |
| SR-07 No default access | M2, M6 | TH-01, TH-14, TH-17 | Anonymous MQTT and SSH passwords are refused. Default logins were not tried | Partial |
| SR-08 Check Mobius over TLS | M8 | TH-04 | The bridge stores readings over TLS. A wrong authority and name were not tried on port 8443 | Partial |
| SR-09 Least privilege | M7, M8 | TH-04, TH-15 | Each app can do only its own job. Seven requests get 4103, an unknown app gets 4107 and a false name gets 403 | Pass |
| SR-10 Valid readings | M3, M10 | TH-07, TH-16 | Missing time, wrong humidity and 99.9 °C fail. The device field is not compared with the topic | Partial |
| SR-11 Retention | M12 | TH-11 | Old test readings and logs are deleted. Deletion in InfluxDB was not tested | Partial |
| SR-12 Privacy | M12 | TH-10 | Only the listed fields are stored, checked in the code | Partial |
| SR-13 Audit | M6, M10 | TH-08, TH-18 | An auditor can read logs without sudo. There is no second copy and the administrator account is shared | Partial |
| SR-14 Alert | M10 | TH-01, TH-17 | Five failures in 40 seconds give an alert and four do not | Pass |
| SR-15 Continuity | M3, M10, M11 | TH-09 | `sensor01` still delivered after `sensor02` was revoked. Readings were not counted during a full attack | Partial |
| SR-16 Freshness | M7 | TH-07 | Old and repeated readings are not refused | Not met |
| SR-17 Rate limit | M5, M10 | TH-09 | The bridge stores one reading a second. The broker does not block a flood | Partial |
| SR-18 Signed updates | M4 | TH-12 | False, changed, old and repeated settings are refused on the simulated node. Not tested on the ESP32 | Partial |
| SR-19 Dashboard login | M6 | TH-14 | Page, data and buttons give 403 without the SSH key | Pass |
| SR-20 Response plan | M11 | TH-13 | Two drills with recorded times. Revoked devices could not return | Pass |
| SR-21 Software and patches | M5 | TH-05 | Software lists are saved. 155 updates are not installed | Partial |
