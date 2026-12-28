# Cayenne petrol bench • 2026-12-28

Reported setup: LILYGO T-2CAN, native TWAI on CAN B, 500 kbit/s, USB power. Measured resistance across the unpowered pair was 63.1 Ω. With SGND only, the controller reported TEC 128, 39 failed transmissions and no TX success. Adding DGND coincided with cluster wake-up.

| Output | Observed |
| --- | --- |
| Backlight | On |
| Coolant and oil | Responded to fixed values |
| Gear | Neutral shown, shifting unverified |
| Tachometer and speedometer | No movement |
| Turn indicators | No response |

Playback remains partially verified. These observations do not establish an ACK count after the wiring change. Next, check the selected replay source channel and compare the values delivered to the firmware against a passive bench trace for IDs 0x107, 0x103, 0x393 and 0x363. Separate fixed initialization messages from changing telemetry before adjusting calibrations.
