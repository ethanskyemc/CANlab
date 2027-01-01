# CANlab 0.7.0 · Reverse engineering toolkit

Open **Toolkit** in the sidebar. It works on recordings in the current project.

- **Bit heatmap:** how often each bit changes, per ID, with counters and checksums marked.
- **Find signals:** compare several recordings. Fields that move in only some of them rank first. **Counters and checksums** also lists constant bits. Detected checksums are XOR, sum, sum with ID, negated sum, and CRC8 (J1850 and 0x2F).
- **Events:** bits that change after your marks, with a confidence score that subtracts how often they change anyway. Press **Mark** while recording, use Trigger coach, or type times in seconds.
- **Before / after:** snapshot the live or replayed bus, do one action, snapshot again. Bits that were already busy are ignored.
- **Graph:** overlay up to four fields from one recording.
- **Tracked signals:** name each one and mark it **Unknown**, **Suspected** or **Confirmed**.

In **Frame monitor**, drag across bits and choose **Create signal**. Across more than one byte, switch between Motorola and Intel order. Any toolkit result can be sent to the DBC editor the same way.

## Limitations

- Scores are clues, not proof. Confirm a signal on the vehicle before relying on it.
- Tested on synthetic recordings and Demo traffic, not on real vehicle logs. A checksum using another algorithm is not detected.
- The toolkit reads whole recordings into memory.
- No physical CAN adapter or vehicle was used. Firmware is unchanged. The app is locally signed, not notarized.
