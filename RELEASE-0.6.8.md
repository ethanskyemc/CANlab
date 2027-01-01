# CANlab 0.6.8 · Settings, paired imports and frame monitor fixes

## New

- **Settings** page: pick the accent color, turn **Play Demo on startup** on or off, show or hide the sidebar and history graph, use compact frame rows, set panel widths and reorder pages.
- **Import recordings** from Projects or Recordings: candump LOG or TXT, CSV and BLF. Import an HSCAN and SWCAN pair and replay them together as channels A and B, lined up by timestamps or starting together. Logs that do not overlap in time are rejected.
- **DBC editor** works per channel (CAN A and CAN B), with separate project and vehicle databases, and **Sample** decodes the selected message from the latest or frozen frame.
- A saved connection profile can be linked to a vehicle.

## Frame monitor

- The **DBC** button opens the editor at the selected ID.
- Filter by **Byte equals**, **Bit set** or **Bit clear** on the selected byte or bit.
- Bytes and bits can be selected while the display is frozen.

## Fixes

- DBC editor toolbar labels are no longer cut off.

## Limitations

- Tested off-screen with made-up logs. The macOS file and color pickers, your own recordings, the Raspberry Pi installer, page reordering, vehicle connection linking and **Sample** were not tried by hand.
- An imported recording has no timeline; use **Replay**.
- No physical CAN adapter or vehicle was used. Firmware is unchanged. Cayenne cluster behavior remains unverified.
- The app is locally signed, not notarized.
