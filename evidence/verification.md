# Verification results · 31 December 2026

| Report reference | Observation |
|---|---|
| E24 | 12/12 broker checks and 16/16 Mobius access tests passed |
| E6–E8 | Administrator path 8 → 6 reachable ports. Second address reached 0 of 8 after filtering |
| E14 | Four failures in 40 seconds produced no alert. Five produced one |
| E23 | Short retention test removed three older readings and preserved two newer ones |
| E25 | A client without a certificate was denied while the board showed live readings |

## E15 · Time to detect in seconds

| Event | Run 1 | Run 2 |
|---|---:|---:|
| no-certificate | 0.0 | 0.1 |
| revoked-certificate | 0.0 | 0.0 |
| topic-violation | 0.0 | 0.0 |
| impossible-value | 0.1 | 0.0 |
| message-flood | 0.4 | 0.4 |
| fake-app-identity | 0.1 | 0.2 |
| access-rules-changed | 0.2 | 0.1 |

Values are recorded to tenths of a second. The simulated node supplied device test traffic. These timings do not establish lossless delivery or verify signed firmware on physical hardware.
