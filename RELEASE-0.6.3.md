# CANlab 0.6.3 · Log details redesign

- Fields are grouped into Session, Engine, Fuel & distance, Driver controls, Body & tires, and Climate & lights, with a count of filled fields for each.
- Search fields by name, or open **Filled in** to check what a recording will include.
- Choices and on/off lists are one-click buttons. Fixes Activity, Ignition, Gear, Cold start and similar fields appearing as free-text boxes.
- Tires, doors and windows are laid out by wheel.
- **Clear all** can be undone. **Add snapshot** shows while recording; details are already included when a recording starts.
- Saved profiles and capture files keep the same format.

Tested in Demo mode with unit tests and the app smoke test. Not tested on a vehicle bus. No firmware or adapter changes. Cayenne speedometer, tachometer and turn indicators remain unverified on the bench.
