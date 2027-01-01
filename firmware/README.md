# Firmware

ESP32-S3 program for `sensor01`. Open `shadowhunter_sensor` in the Arduino IDE.

| File | Job |
|---|---|
| `shadowhunter_sensor.ino` | Reads the sensors, makes the key, connects with mutual TLS and sends readings |
| `update.h` | Checks the signature and version of a firmware update. Not tested on the board yet |
| `update_key.h` | Public key that checks updates. Replace it with your own |
| `version.h` | Firmware version |

The pins, LED colours, button and USB commands are listed at the top of the `.ino` file. [Setup step 6](../docs/setup.md#6-board) explains how to give the board its certificate.
