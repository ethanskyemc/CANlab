CANlab 0.2 | Raspberry Pi OS desktop (64-bit, Bookworm or newer)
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
