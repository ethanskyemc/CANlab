# CANlab 0.6.2 · Vehicle VIN lookup

Choose **Add vehicle** or open **VIN decoder** from Log details or Vehicle.
Enter a 17-character VIN, choose a lookup, review the results and edit the
profile name. Select **Apply to vehicle**, then **Save profile** in Log details.
Use a unique name for each VIN. Manual profiles still work without a VIN.

- **Decode online** sends the VIN to NHTSA vPIC. Available specifications vary by vehicle. Review warnings before using results.
- **Decode offline** estimates make and year from the built-in table. Network failures also use this estimate. Some makes and year cycles may be missing or inaccurate.
- Saved VINs and details are plain text in ~/CANlabData/profiles.json. Capture snapshots omit the VIN field and its details. Profile names appear in recordings.
- Includes code from [Wal33D/nhtsa-vin-decoder](https://github.com/Wal33D/nhtsa-vin-decoder) under MIT.

No firmware or adapter changes. Cayenne speedometer, tachometer and turn indicators remain unverified on the bench.
