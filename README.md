# CANlab

CAN recording, signal analysis, and isolated instrument cluster playback for Apple Silicon and Raspberry Pi.

[Mac app 0.6.5](https://github.com/ethanskyemc/CANlab/releases/tag/v0.6.5) · [CayenneBench 0.5.5](https://github.com/ethanskyemc/CANlab/releases/tag/cayenne-v0.5.5) · [All downloads](https://github.com/ethanskyemc/CANlab/releases)

![CANlab bus overview with sample data](design/CANlab-Overview.png)

## Getting started

[DBC editor page](RELEASE-0.6.5.md) · [Vehicle, coach and recordings](RELEASE-0.6.4.md) · [Log details](RELEASE-0.6.3.md) · [VIN profiles](RELEASE-0.6.2.md) · [Desktop DBC editor](RELEASE-0.6.1.md) · [0.6.0 features and demo walkthrough](RELEASE-0.6.0.md)

- **Mac** — Unzip the arm64 application. The local build is ad-hoc signed. See [Mac setup](MAC.txt) for Kvaser and USB profiles.
- **Raspberry Pi** — Run `bash install.sh` from the checkout. See [connections and replay](QUICKSTART.txt).
- **Cayenne cluster** — Read [bench setup](BENCH.txt) first. Use an isolated bench only. The sample file can advance a physical odometer. Review [bench findings](BENCH-STATUS.md) before testing.

## Development

Run `python3 -m unittest -v` and `python3 test_hunt.py` with pyserial and the app dependencies installed. See [release instructions](AGENTS.md). Use `tools/release.sh TAG NOTES_FILE ARCHIVE...` after reviewing and staging the release changes.

The initial commits reconstruct saved snapshots in release order. Import dates are not the original release dates. Tags beginning with v identify desktop releases. Tags beginning with cayenne-v identify firmware. The original browser prototype is in legacy. Design references and preview images are in design.

The MacCAN driver and CANExplorer adapter notices are in maccan. CayenneBench is derived from InfoX1337's xConnect adaptation and includes its [GPL license](CayenneBench/LICENSE).

## Database editor

Open **DBC editor** in the sidebar. The draft stays while you use other pages; save or discard it before switching projects or quitting.

![Desktop database overview](design/Database-overview.png)

![Message layout with Intel and Motorola bit numbering](design/Database-layout.png)
