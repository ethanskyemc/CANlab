CANlab 0.4 | Raspberry Pi OS desktop (64-bit, Bookworm or newer)
Run bash install.sh from this folder. Keep folder in place for launcher.
Start in Demo. Record, tap bytes, stop. Logs use host receive time.
For a kernel-only test run sudo modprobe vcan, then
sudo ip link add dev vcan0 type vcan
sudo ip link set vcan0 up
Scan, choose vcan0, Connect. In another terminal run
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
