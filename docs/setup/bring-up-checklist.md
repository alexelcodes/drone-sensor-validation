# Bring-up checklist

Checks done once after the hardware was set up, before the measurements. Each item lists the evidence.

## Hardware

- [x] Pixhawk and connected hardware are identified.
  - Evidence: hardware confirmed via `dmesg` in QGC MAVLink Console (BMI088 accel/gyro, ICM-42688-P, IST8310 magnetometer, MS5611 barometer). Airframe `4015_holybro_s500`, see [`setup-and-recovery.md`](setup-and-recovery.md).
- [x] Wiring and connections are documented.
  - Evidence: [wiring and power diagram](setup-and-recovery.md#wiring-and-power-diagram).

## Software and configuration

- [x] Required software is installed and working.
  - Evidence: QGroundControl confirmed working (dmesg, sensor checks, capture); Python 3.14.7; pymavlink 2.4.50 (2.4.49 crashed on some messages; see [`requirements.txt`](../../requirements.txt)), confirmed working via [`test_pymavlink.py`](../../scripts/test_pymavlink.py).
- [x] Firmware and software versions are recorded.
  - Evidence: PX4 1.17.0 (seen on QGroundControl Airframe page, and recorded in [`pixhawk6c_px4_1.17.0.params`](../../baseline/pixhawk6c_px4_1.17.0.params)).
- [x] Initial configuration is saved.
  - Evidence: saved as [`pixhawk6c_px4_1.17.0.params`](../../baseline/pixhawk6c_px4_1.17.0.params) (1109 parameters, PX4 1.17.0, Multi-Rotor).

## Sensors and data

- [x] Sensor values can be manually verified.
  - Evidence: see [`manual-sensor-check.md`](manual-sensor-check.md): accel, gyro, baro, mag confirmed via `listener` in QGC MAVLink Console; GPS topic publishes; no fix indoors without a signal source. GPS was later measured with a GPS repeater and outdoors (E5).
- [x] MAVLink heartbeat is received.
  - Evidence: confirmed via [`check_connection.py`](../../scripts/check_connection.py) (`Heartbeat received! system=1, component=0`, `Wire protocol version: 2.0`).
- [x] Onboard logs can be retrieved.
  - Evidence: `SDLOG_MODE` changed to enable logging without arming; log downloaded via QGC and converted to CSV. See [`setup-and-recovery.md`](setup-and-recovery.md#onboard-logging).
- [x] Machine-readable telemetry capture works.
  - Evidence: [`test_pymavlink.py`](../../scripts/test_pymavlink.py) captures live MAVLink telemetry to CSV: [`telemetry_capture.csv`](../../baseline/telemetry_capture.csv) (24 message types, 30s capture), with a summary in [`capture_summary.txt`](../../baseline/capture_summary.txt).
- [x] Example data has been saved.
  - Evidence: [`telemetry_capture.csv`](../../baseline/telemetry_capture.csv) (24 message types, MAVLink capture), [`log_0_2026-9-22-15-45-14.ulg`](../../baseline/log_0_2026-9-22-15-45-14.ulg) (onboard log, can be converted to CSV with `ulog2csv`), and [`manual-sensor-check.md`](manual-sensor-check.md) (manual sensor readings).

## Robustness and recovery

- [x] Hardware can be disconnected and reconnected successfully.
  - Evidence: USB cable physically disconnected and reconnected; port remained stable (`/dev/tty.usbmodem01`), heartbeat confirmed again via [`check_connection.py`](../../scripts/check_connection.py).
- [x] Basic operations work after reconnecting.
  - Evidence: after reconnect, confirmed Communication via [`test_pymavlink.py`](../../scripts/test_pymavlink.py) (25 message types received, including `GPS_RAW_INT`) and Sensor data via `listener sensor_accel` in QGC MAVLink Console (both accel instances reporting, error_count: 0).
- [x] Recovery procedure has been tested successfully.
  - Evidence: loaded [`pixhawk6c_px4_1.17.0.params`](../../baseline/pixhawk6c_px4_1.17.0.params) via QGC Parameters → "Load from file for review..."; correctly detected and reverted the one deliberate change (`SDLOG_MODE`), 1108/1109 already matched. Applied without errors, confirmed working via [`check_connection.py`](../../scripts/check_connection.py) afterward.
