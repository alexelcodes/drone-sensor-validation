# Baseline

The known starting state of the flight controller, recorded during the hardware bring-up ([bring-up checklist](../docs/setup/bring-up-checklist.md)).

| File | What it is |
| --- | --- |
| [`pixhawk6c_px4_1.17.0.params`](pixhawk6c_px4_1.17.0.params) | all 1109 PX4 1.17.0 parameters, exported from QGroundControl. The reference configuration for every test and for the [recovery procedure](../docs/setup/setup-and-recovery.md#recovery-procedure) |
| [`telemetry_capture.csv`](telemetry_capture.csv) | first 30 s MAVLink capture over USB (24 message types), recorded with [`test_pymavlink.py`](../scripts/test_pymavlink.py) |
| [`capture_summary.txt`](capture_summary.txt) | message counts and rates of that capture |
| `log_0_2026-9-22-15-45-14.ulg` | first onboard log from the SD card. Convert to CSV with `ulog2csv` ([how](../docs/setup/setup-and-recovery.md#onboard-logging)) |
