# Testing

## Without a gateway

These run on any computer with Python 3, bash and git. GitHub runs them on every push.

```bash
cd gateway && python3 test_rules.py && cd ..
python3 .github/scripts/check_repo.py
```

`test_rules.py` checks the detection and validation rules. `check_repo.py` checks that the Python and shell files parse, that the JSON is valid and that links between the documents work.

## On the gateway

Run these in `~/shadowhunter` on your own testbed.

| Command | Checks | Changes |
|---|---|---|
| `python3 test_broker.py` | Certificates, server name and topic rules on the real broker | Raises alerts |
| `python3 setup_mobius.py` | Creates missing resources and rules, then runs 16 access tests | Adds what is missing |
| `python3 attack_times.py` | Seven attacks and the time to detect each one | Raises alerts. Changes one access policy and puts it back |
| `python3 test_updates.py` | Signed settings over MQTT with changed, fake and old files | Restarts the simulated node and updates its settings |
| `python3 test_alert_rule.py` | Four failures give no alert, five give one | Raises alerts |
| `python3 retention.py test` | Deletes by age in a separate container | Removes its test container |
| `./test_revoke.sh` | The revocation script from start to end | Nothing real. Uses its own authority and broker |
| `./test_psk.sh` | Certificate login against shared key login | Nothing real. Uses its own broker |
| `./test_lab5a.sh` | oneM2M discovery, commands and access rules with simulated bulbs | Nothing real. Uses its own Mobius |
| `./scan.sh` | Open ports, TLS versions and SSH settings | Nothing |

Some tests need the revoked `sensor02` certificate and a `sensor01` certificate in `~/pki`. The [setup guide](setup.md#2-certificates) explains both.

Run `python3 test_updates.py` with a newer settings version each time. Make one on the laptop with `python laptop/make_config.py VERSION` and copy `gateway/config_updates` to the gateway.

## On the laptop

| Command | Checks |
|---|---|
| `python laptop/port_scan.py` | TCP ports of the gateway that answer |
| `python laptop/read_capture.py OLD.pcap NEW.pcap` | What a listener can read before and after TLS |
| `python laptop/test_lab5a_groups.py FOLDER` | oneM2M groups on a separate MySQL. The folder needs a copy of Mobius in `app` |

## Results

See the [summary](../evidence/verification.md) and the [saved outputs](../evidence/results/). Files with SIMULATED in the name used simulated devices.
