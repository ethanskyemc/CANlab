# CANlab 0.6.5 · DBC editor in the main window

- **DBC editor** is now a page in the sidebar, styled like the rest of the workspace, instead of a separate window.
- Keeps the object tree, sortable tables, message, signal and node properties, the bit layout, source editing, undo and redo, and keyboard shortcuts. Ranked signals from Recordings and GNSS review open there.
- Unsaved changes stay while you use other pages. Save or discard them before switching projects. Closing or quitting asks first.
- Table columns sort, but can no longer be dragged into a different order.
- The database file format and save revisions are unchanged.

Tested in Demo mode with unit tests, the app smoke test and simulated clicks on sample data. Not tried: the Open and Export file pickers, the right-click menu, or your own DBC files; keep a copy of important databases. No firmware or adapter changes. Cayenne speedometer, tachometer and turn indicators remain unverified on the bench.
