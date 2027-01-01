CANlab 0.6.7 | Raspberry Pi OS desktop (64-bit, Bookworm or newer)
Read QUICKSTART.txt first for 0.5.0 connections, settings and limitations.
Run bash install.sh from this folder. Keep folder in place for launcher.
Start in Demo. Record, tap bytes, stop. Logs use host receive time.
For a kernel-only test run sudo modprobe vcan, then
sudo ip link add dev vcan0 type vcan
sudo ip link set vcan0 up
Connections > SocketCAN, choose vcan0, Connect. In another terminal run
cangen vcan0 -I 120 -L 8 -g 50
Stop generator with Ctrl+C. To remove this test device:
sudo ip link delete vcan0
Copy a matching database to ~/CANlabData/active.dbc and tap Reload DBC.
Optional desktop login startup after successful launch:
mkdir -p ~/.config/autostart
cp ~/.local/share/applications/canlab.desktop ~/.config/autostart/
Starts in Demo. No adapter configuration or hardware silent mode enforcement.
One preconfigured SocketCAN device at a time. Verify listen-only before vehicle use.
No loss counters or rotation yet. Monitor storage and stop before shutdown.

VehicleLab workflow
Select the already configured can0 and Connect. Tap a row or byte, then Set baseline with the simulated input off. Change one input and watch the yellow outlines. Returning to baseline clears the outline, while the flip count remains. Bit 7 is the MSB. Rising green, falling pink, blue for a burst of four or more edges less than 250 ms apart. Colors fade. Purple means stable high. The graph plots the byte. Hz counts frames in the past second (cap 20000 per ID). Freeze holds the display while capture continues. DBC reloads ~/CANlabData/active.dbc. No hardware configuration changes.

Find bits searches across the connected channel. Learn for 5–10 seconds without changing inputs, then tap Watch. Bits changing during learning are excluded. IDs need at least two baseline samples and a consistent payload length. Brief pulses remain listed after returning to baseline. Flip counts in the list start at Watch, independently of the single-ID inspector. Clear ends the search. Freeze pauses display only. The Demo switch toggles ID 123 byte 4 bit 3 in Demo only. Results are candidates, not confirmed signal definitions.

0.4.1  |  Capture
Keep your 0.4 folder as a backup. On an already provisioned Pi, run bash run.sh
from the new folder (if 0.4 used a private .venv, run bash install.sh again).
The installer updates the desktop launcher. Existing ~/CANlabData files stay in place.

Choose Log details from the start screen. Start with Vehicle and Activity in Session.
Fields are grouped on the left; search by name or open Filled in to check them. Save profile
stores ALL entered values locally by vehicle name, replacing that profile.
Check stale values after loading. Blank fields are unknown. Fuel uses 16
increments, other position estimates are percentages of gauge travel, not
physical units. Photo path references a local image; it does not copy it.
The Vehicle tab groups the corners and steering control. Select individual
lighting/climate items to toggle them. Off means none selected.

Record starts a candump .log plus a same-name .jsonl timeline. Keep both.
Use Add snapshot after changing details during a capture, including before
Stop if you want a final state. Timestamps use host Unix time. Read from bus merges
recent measurements, overwriting matching fields. Snapshot autofill only fills
blanks. Receive-only: no PID requests. Supports observed standard 7E8–7EF
Mode 01 PID 2F replies and selected exact DBC names/units (see lab.py).
Only the latest frame per ID within 3 seconds is checked. Check the DBC
matches the vehicle. Neither logs nor metadata are encrypted by this app.

Trigger coach: name the action and start an experiment while recording.
Guided has 5 s baseline bookends. Custom accepts space-separated tokens:
1 2 3 H Up Down 25 50 75 100 0 Left Center Right Open Close ACC Run Off Start Idle.
Numbers 1–3 are tap counts; H is a hold. Other cues are target states,
not measured motion. Audio uses the desktop alert, which may be muted.
Mark real presses using the pad or Space with pad focus. End experiment
leaves recording active. Analog records changes, with optional spring return.
Use stationary tests or have a passenger operate the app.
Demo check: in Manual, wait 2 seconds, hold the pad 1 second, release,
repeat at irregular intervals, wait 2 seconds, end and stop. Recordings > Find signals >
Actual input > Rank signals should include 123 B4.3. Confirm/Reject appends a note.

Review scans completed paired logs. Ranking uses signed Pearson correlation
on individual bits, bytes and adjacent unsigned 16-bit words in both orders.
Positive delay means frames follow the reference. Binary references include
a toggle hypothesis. Uses up to about 2000 time bins per ID, minimum 20,
absolute correlation >= 0.35, top 100. High churn is a rough counter/checksum
filter; turn it off for rapidly changing analog values. Repeated or short
patterns can produce false matches. No automatic DBC changes.
Compare logs requires at least 3 logs with varying numeric or cold-start
values. It uses the FIRST snapshot and median byte values of the first 50
frames per ID after it. Filter by exact vehicle and activity to avoid mixed
datasets. Estimated gauge percentages and physical units are not equivalent;
use consistent sources for comparisons. Large logs may take time to scan.
Run python3 test_capture.py and python3 test_hunt.py for regression checks.

0.4.2 | Qt workspace redesign
Start screen > Manage connections opens the interface controls in Frame monitor.
Select a channel and press Connect. Demo is simulated. Bus overview shows the
latest five frames and 60 one-second samples of summed per-ID receive rates
(capped at 20,000 Hz per ID). Pausing stops display samples only. RX active
does not certify hardware bus health. Select a recent row to inspect the ID.
The CAN LAB mark returns home. Add vehicle opens Log details; enter Vehicle
and use Save profile. End any active experiment before switching tools.
This build uses the existing capture format and the same data directory.
