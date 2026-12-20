# Reproducible setup

#### Hardware

- Holybro S500 V2 kit with Pixhawk 6C (airframe: Holybro S500, `4015_holybro_s500`)
- GPS: M10 (port: /dev/ttyS0)
- SLAMTEC RPLIDAR A1M8 (on the airframe, not used in the measurements)
- Vapex 4S 14.8 V 5000 mAh 30C Premium LiPo battery
- PM02 V3-12S Power Module
- SiK Telemetry Radio V3 433 MHz (port: /dev/ttyS5 @ 57600 baud)
- Hobbywing UBEC 5A V2 AIR, 2–8S
- RadioMaster RP1 V2 ELRS 2.4 GHz nano receiver
- A Linux computer
- Other sensors used:
  - Accel/Gyro: ICM-42688-P
  - Accel/Gyro: BMI088
  - Magnetometer: IST8310 (2 instances)
  - Barometer: MS5611

#### Software

- Firmware: PX4, version 1.17.0 (confirmed via QGroundControl Airframe page and [`pixhawk6c_px4_1.17.0.params`](../../baseline/pixhawk6c_px4_1.17.0.params))
- Ground-control software: QGroundControl. Mission Planner is made for ArduPilot and is not suitable for setting up PX4.
- MAVLink: MAVLink 2 (protocol version 2.0, confirmed live via pymavlink)
- Python: 3.14.7
- Libraries: pymavlink, pyserial, pyulog (see [`requirements.txt`](../../requirements.txt) for pinned versions)

#### Setup

1. Connect Pixhawk to the hardware.
2. Connect Pixhawk to the ground computer through MAVLink.
3. Create and activate a virtual environment, then install the dependencies (in the repository root folder):
   - macOS / Linux: `python3 -m venv .venv`, then `source .venv/bin/activate`
   - Windows (PowerShell): `py -m venv .venv`, then `.\.venv\Scripts\Activate.ps1`
   - All: `pip install -r requirements.txt` (see [`requirements.txt`](../../requirements.txt))
4. Close QGroundControl / Mission Planner before running the scripts. Only one program can use the serial port at a time, otherwise the script fails with a port error.
5. Run connection check: `python scripts/check_connection.py` — verify heartbeat reception.
6. Run telemetry capture: `python scripts/test_pymavlink.py` — verify sensor data and start telemetry capture/logging.

The scripts find the Pixhawk port automatically. If that does not work, give the port at the end of the command, e.g. `python scripts/check_connection.py COM3`. To find the port:
- macOS: `ls /dev/tty.*` (look for `usbmodem`)
- Linux: `ls /dev/ttyACM*`
- Windows: Device Manager → Ports (COM & LPT)

#### Configuration

Baseline configuration: saved as [`pixhawk6c_px4_1.17.0.params`](../../baseline/pixhawk6c_px4_1.17.0.params) (exported from QGroundControl, PX4 1.17.0, 1109 parameters).

Only the calibrations (`CAL_*`, `SENS_BOARD_*_OFF`) depend on the individual board.

Main settings:

- Airframe: Holybro S500 (`SYS_AUTOSTART` = 4015)
- `CBRK_BUZZER` = 782097 (all sounds off)
- Magnetometer: only the one in the GPS module. The internal one is off (priority 0), so without the GPS module there is no magnetometer.

To set up a drone from scratch (QGC → Vehicle Setup):

1. Parameters → Tools → Reset all to firmware's defaults, then reboot.
2. Airframe → Quadrotor x → Holybro S500 → Apply and Restart.
3. Sensors → Accelerometer, Compass (GPS module fixed on the frame), Level Horizon.
4. Parameters → `CBRK_BUZZER` = 782097, then reboot.
5. Parameters → Tools → Save to file.

### Wiring and power diagram

![Wiring and power diagram](wiring-diagram.svg)

#### Onboard logging

With `SDLOG_MODE = 0` ("when armed until disarm") the onboard logger
does not write logs, because the drone is never armed (ground-only
safety rules). To record a log on the bench, set `SDLOG_MODE` to 2
("from boot until shutdown") in QGC → Vehicle Setup → Parameters, and
set it back to 0 afterwards.

To retrieve logs: QGroundControl → Analyze Tools → Log Download →
select log → Download.

To convert to CSV: `ulog2csv <file>.ulg -o <output-dir>` (pyulog).

Example: [`log_0_2026-9-22-15-45-14.ulg`](../../baseline/log_0_2026-9-22-15-45-14.ulg). Convert it to CSV with the command above.

# Recovery procedure

Before a session, check that the Pixhawk runs PX4 1.17.0: QGC → Vehicle Setup → Summary, or `ver all` in QGC → Analyze Tools → MAVLink Console.

**If it is not PX4 1.17.0** (for example ArduPilot):

1. Download [px4_fmu-v6c_default.px4 (v1.17.0)](https://github.com/PX4/PX4-Autopilot/releases/download/v1.17.0/px4_fmu-v6c_default.px4) from the official PX4 release. Do not use the QGC default, it may install a newer version.
2. QGC → Vehicle Setup → Firmware, replug the USB cable, choose PX4 Pro → Advanced settings → Custom firmware file, select the file.
3. Restore the parameters (below), then calibrate: Vehicle Setup → Sensors → Accelerometer, Compass, Level Horizon.

Correct `ver all` output: `PX4 version: Release 1.17.0`, `HW arch: PX4_FMU_V6C`.

**Restore the parameters:**

1. In your ground-control software, go to the vehicle's Parameters screen and load the saved parameter file for review (in QGroundControl: **Vehicle Configuration → Parameters → Tools → Load from file for review...**).
2. Select [`pixhawk6c_px4_1.17.0.params`](../../baseline/pixhawk6c_px4_1.17.0.params).
3. Review the changes shown (parameters that differ from the file) and apply them. When restoring on a different board, do not apply the calibrations (`CAL_*`, `SENS_BOARD_*_OFF`): calibrate that board instead (QGC → Vehicle Setup → Sensors).
4. Reboot the vehicle if prompted.
5. Verify basic operations:
   - Heartbeat
   - Communication
   - Sensor data
