# CANlab 0.6.0

- Projects group recordings, imported tracks and an active DBC in separate folders. The Default project uses the original CANlabData folder. Connection and vehicle profiles are shared. The app opens in Default on launch.
- Import timestamped candump logs. An adjacent same-name JSONL timeline is copied if present.
- Import, edit, validate and activate a DBC. The signal form creates messages or adds signals to the draft. The previous active file is backed up under revisions. Review generated text before saving because the signal form reserializes the database through cantools.
- Discover signed 8-bit and signed 16-bit signals in addition to existing formats. Compare recordings using the first snapshot and the following 50 samples per ID, or the last snapshot and its preceding 50 samples. Candidate rows open in the DBC editor. Verify frame length, scaling and offset before activation.
- GNSS review imports GPX tracks or CSV with timestamp, lat, lon and optional speed_kmh. Use Unix seconds, milliseconds or ISO 8601 with a time zone. Missing speed is estimated from fixes. Scrub the offline route, adjust time alignment and rank CAN fields by speed correlation. A positive offset moves GNSS timestamps later. Matching needs 20 fixes per ID within 0.5 seconds. Long tracks are sampled.

## Try it offline

Open Bus overview, then Projects. Create a test project and choose Add demo pair. In GNSS, load Speed-demo.csv and rank signals against Speed-demo. Select A:310 B0 big16. Set the name to RoadSpeed, length to 16, start bit to 7, scale to 0.01 and unit to km/h. Add to draft, validate and save. Replay the synthetic Speed-demo.log through Screen only and inspect A:310.

## Limits

GNSS is file-based. Both CAN channels still share the project's active DBC. Correlations are candidates, especially with few logs. No changes to CayenneBench firmware or gauge calibration. Mac build is ad-hoc signed for Apple Silicon. Physical adapters and Raspberry Pi have not been retested for this release.
