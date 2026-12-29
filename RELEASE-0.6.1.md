# CANlab 0.6.1 — Desktop DBC editor

Open **DBC editor** in the sidebar. The separate light desktop window opens the current project's database. Close it to return to the monitor. Capture continues in the background.

- Browse Networks, Network nodes, Messages, Signals, Value tables and Attribute definitions in the left tree. Expand nodes for Tx and Rx assignments.
- Select a branch to list its objects. Sort or move columns, filter the current table with Find, or switch between decimal and hexadecimal IDs.
- Double-click an object to edit its definition. Use Message or Signal to add a new object. Add a signal from a message's Layout tab by double-clicking an unoccupied bit. Double-click a colored cell to edit its signal.
- Define Intel or Motorola byte order, signedness, factor, offset, physical range, units, receivers, comments and value descriptions. A message's Layout tab displays bits 7 through 0 and identifies shared multiplexed cells.
- Open imports a DBC into the draft. Save activates the draft for the current project and backs up the previous file. Export writes a separate copy. Undo and Redo retain up to 30 recent edits. The Source command opens the text editor.
- Ranked signal candidates from GNSS and Recordings open the same message and signal dialogs. Check the suggested bit layout, physical scaling and frame length before saving.

## Scope

Attribute definitions and global value tables are browsable. Use Source to change those definitions or configure multiplexing. Layout changes use property dialogs with no drag-to-resize. Structured edits reserialize through cantools and may normalize formatting or omit unsupported vendor metadata. Keep the original DBC. The Apple Silicon app is ad-hoc signed. This release changes no adapter or cluster firmware.

Tested with 22 automated tests, the bit-search regression script, offscreen Qt previews, and in-memory edits of a 16-message, 44-signal database. No physical adapter retest.
