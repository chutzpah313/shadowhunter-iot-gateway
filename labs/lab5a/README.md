# Lab 5A: oneM2M application development

Two simulated light bulbs, a user app and an intruder on a separate Mobius. The bulbs are programs and not real devices. This lab does not touch the project's own Mobius.

| Test | Script | Result |
|---|---|---|
| Discovery, commands through a subscription and an access rule, on SQLite | [`test_lab5a.sh`](../../gateway/test_lab5a.sh) | [19 of 19](../../evidence/results/lab5a_bulbs_SIMULATED.txt) |
| Groups and one command for all bulbs, on MySQL 8.4 | [`test_lab5a_groups.py`](../../laptop/test_lab5a_groups.py) | [18 of 18](../../evidence/results/lab5a_groups_mysql_SIMULATED.txt) |

## What we learned

- Groups need MySQL. On SQLite Mobius answers 5001.
- Each resource needs its own access rule. The intruder sent one command to the group. Bulb 1 had no rule and switched. Bulb 2 had a rule and refused with 4103.
- Mobius still answered 2000 for the whole group. A log that keeps only the main answer would miss the refusal.
