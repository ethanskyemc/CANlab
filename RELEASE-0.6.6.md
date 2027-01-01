# CANlab 0.6.6 · VehicleLab simulator

Open **Simulator** and select one connected interface on an isolated CAN bench. Choose Powertrain at 500 kbit/s or Body at 125 kbit/s. Match the adapter bitrate, confirm the bench setup and press **Start transmission**. Transmission starts disarmed. **Stop TX** stays available across pages.

- Generic ICE 1.1.0 provides 29 synthetic periodic messages across the two networks. Dynamic mode models the drivetrain. Manual mode sets speed, RPM and fuel directly.
- Kvaser Mac switches from listen-only to active mode during a run. SocketCAN, WiCAN Pro and USB SLCAN require a transmit-capable configuration.
- Frame monitor decodes the selected channel with the bundled DBC during the run. The counter tracks adapter submissions. Use a second node to confirm reception.
- Desktop simulation covers periodic traffic and omits OBD-II replies. Source builds require a C++17 compiler.

Local TCP loopback covered both networks and stopping transmission. Physical CAN transmission, adapter timing and Cayenne cluster behavior remain unverified.
