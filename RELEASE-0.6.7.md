# CANlab 0.6.7 · VehicleLab dashboard

Open **Simulator** to use the full VehicleLab bench. The instrument cluster, vehicle diagram, sensor overrides, speed and RPM history, virtual ECU controls, fault injection, diagnostics and CAN monitor are available in one workspace. The model runs while transmission is disarmed.

- Select a connected adapter and one synthetic network. Powertrain defaults to 500 kbit/s and Body to 125 kbit/s. Confirm the isolated bench and matching bitrate before starting. Stop TX stays visible across pages.
- Powertrain supports OBD-II and ISO-TP replies, trouble codes, freeze frames, readiness monitors and diagnostic logs. The monitor counts submitted frames. Hardware error counters depend on the adapter.
- The Apple Silicon app bundles Qt WebEngine. Source installations need PyQt6-WebEngine for the full dashboard and a C++17 compiler. The bundled ArduinoJson license is in vehiclelab/vendor/ArduinoJson.

Local TCP loopback verified sensor overrides, diagnostic requests and stopping transmission. Physical CAN timing, scan-tool interoperability and Cayenne cluster behavior remain unverified.
