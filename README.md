# CANlab

CAN recording, signal analysis, and isolated instrument cluster playback for Apple Silicon and Raspberry Pi.

[Mac app 0.7.0](https://github.com/ethanskyemc/CANlab/releases/tag/v0.7.0) · [CayenneBench 0.5.5](https://github.com/ethanskyemc/CANlab/releases/tag/cayenne-v0.5.5) · [All downloads](https://github.com/ethanskyemc/CANlab/releases)

![CANlab bus overview with sample data](design/CANlab-Overview.png)

## Workspace

Settings controls the accent color, startup Demo, sidebar, page order, frame
density, graph visibility and panel widths. Freeze preserves the displayed
frames and history while the receiver runs. Select a byte or bit to plot it.
Use the filter beside the ID search to match values in that byte or bit.

Choose a saved vehicle on the start screen or Vehicle page. In Connections,
save a named profile and select Link to vehicle. Choosing a vehicle preselects
that profile for the next connection. Each project has separate A and B DBCs
for each vehicle. Select Project defaults on Vehicle for the project-wide pair.
The original active.dbc is the default channel A database. In DBC editor, Open
loads a draft and Save activates it. Sample decodes the selected message from
the latest or frozen frame using the draft.

Projects and Recordings import timestamped candump LOG or TXT, BLF and CSV.
CSV uses timestamp in seconds, hexadecimal ID and data, with optional channel.
For HSCAN + SWCAN, choose one file per bus. A is HSCAN and B is SWCAN. Line them up by
timestamps when both share a clock, or choose Starting together, and adjust the
SWCAN offset in seconds. Logs that do not overlap in time are rejected. Replay shows both buses in Frame monitor.

## Toolkit

Toolkit shows bit change heatmaps, finds signals across recordings, detects
counters and checksums, scores bits against marked events, compares the bus
before and after an action, graphs candidates and tracks each signal as
Unknown, Suspected or Confirmed. In Frame monitor, drag across bits to create a
DBC signal.

## Simulator

Connect an isolated Classical CAN bench through **Manage connections**, then open
**Simulator**. Select one connected channel and the VehicleLab Generic ICE 1.1.0
synthetic network. Powertrain uses 500 kbit/s and Body uses 125 kbit/s.
Set the interface bitrate before starting. Kvaser Mac switches from listen-only
to active mode during the run. SocketCAN, WiCAN Pro TCP SLCAN and USB SLCAN
need a transmit-capable configuration. For SLCAN, use a streaming adapter that
accepts standard and extended transmit commands.

Confirm the bench and bitrate, then press **Start transmission**. Dynamic mode
uses the VehicleLab model. Select Start in P or N for at least 650 ms, then Run
and D. Manual mode sets speed, RPM and fuel directly. **Stop TX** is available
across pages. Disconnecting or changing connections ends the run.

The counter tracks submissions to the adapter. Confirm reception on a second
node. Frame monitor decodes the selected channel with the bundled DBC during
the run. The full dashboard includes the instrument cluster, vehicle overrides, virtual
ECUs, fault injection, OBD-II and ISO-TP responses on the powertrain network.
The desktop bench maps one network to one interface at a time. Adapter error
counters depend on the connected hardware. Source runs require a C++17 compiler
and PyQt6-WebEngine for the full dashboard. The Mac build bundles both the model
and the renderer.

## Getting started

[Reverse engineering toolkit](RELEASE-0.7.0.md) · [Settings and imports](RELEASE-0.6.8.md) · [VehicleLab dashboard](RELEASE-0.6.7.md) · [Simulator](RELEASE-0.6.6.md) · [DBC editor page](RELEASE-0.6.5.md) · [Vehicle, coach and recordings](RELEASE-0.6.4.md) · [Log details](RELEASE-0.6.3.md) · [VIN profiles](RELEASE-0.6.2.md) · [Desktop DBC editor](RELEASE-0.6.1.md) · [0.6.0 features and demo walkthrough](RELEASE-0.6.0.md)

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
