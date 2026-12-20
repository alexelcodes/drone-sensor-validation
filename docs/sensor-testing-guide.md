# Sensor testing guide

How to plan, run and analyse the sensor experiments with the test app.

- **Sensors of the drone:** [sensor-architecture.md](sensor-architecture.md)
- **Measurement plan (E1–E5):** [measurement-plan.md](measurement-plan.md)
- **Degradation experiment:** E3, see [plan section 6](measurement-plan.md#6-degradation-experiment) and [report section 8](sensor-report.md#8-degradation-experiment)
- **Analysis and final report:** [sensor-report.md](sensor-report.md)

## Workflow

**plan → test run → measure → analyse → report**

1. **Plan:** describe the experiment in [measurement-plan.md](measurement-plan.md) (10 questions, expected result).
2. **Test run:** check that the app records what the plan needs.
3. **Measure:** record the real runs and commit the experiment folder (without test runs).
4. **Analyse:** check the results and the verdict, write in the Notes what happened.
5. **Report:** add the results to [sensor-report.md](sensor-report.md) and the links to the [Experiments](#experiments) table.

## Experiments

| Plan | Measurement | Final report |
| --- | --- | --- |
| [E1 Gyroscope noise](measurement-plan.md#e1-gyroscope-noise) | [test_gyro_2026-11-10_1413](../experiments/test_gyro_2026-11-10_1413/test_gyro_2026-11-10_1413.md) | [7.1](sensor-report.md#71-e1-gyroscope-noise) |
| [E2 Accelerometer noise](measurement-plan.md#e2-accelerometer-noise) | [test_accel_2026-11-20_1040](../experiments/test_accel_2026-11-20_1040/test_accel_2026-11-20_1040.md) | [7.2](sensor-report.md#72-e2-accelerometer-noise) |
| [E3 Magnetic interference](measurement-plan.md#e3-magnetic-interference) | [test_mag_2026-11-06_1741](../experiments/test_mag_2026-11-06_1741/test_mag_2026-11-06_1741.md) | [7.3](sensor-report.md#73-e3-magnetic-interference) |
| ↳ [Degradation experiment](measurement-plan.md#6-degradation-experiment) | [test_mag_2026-11-06_1741](../experiments/test_mag_2026-11-06_1741/test_mag_2026-11-06_1741.md) | [8](sensor-report.md#8-degradation-experiment) |
| [E4 Barometer stability](measurement-plan.md#e4-barometer-stability) | [test_baro_2026-11-20_1245](../experiments/test_baro_2026-11-20_1245/test_baro_2026-11-20_1245.md) | [7.4](sensor-report.md#74-e4-barometer-stability) |
| [E5 GPS position stability](measurement-plan.md#e5-gps-position-stability) | [test_gps_2026-11-10_1717](../experiments/test_gps_2026-11-10_1717/test_gps_2026-11-10_1717.md) | [7.5](sensor-report.md#75-e5-gps-position-stability) |

## Folders

```
docs/
├── sensor-architecture.md   which sensors the drone has and where the data comes from
├── measurement-plan.md      measurement plan
├── sensor-report.md         final sensor report
└── sensor-testing-guide.md  this guide
scripts/                     programs
├── experiment_app.py        app for running an experiment (in the browser)
├── sensor_capture.py        records sensor data to CSV (used by the app, can also run alone)
├── check_data.py            checks the CSV files (samples, gaps, empty values)
├── gps_raw.py               reads the raw GPS data from a PX4 log and decodes it
├── lidar_check.py           quick lidar test
└── lidar_view.py            live lidar view
experiments/                 saved experiments, each in its own subfolder
```

## Setup

**Linux (Ubuntu/Debian):** first install Python, pip and venv, then check the versions:

```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv
python3 --version
pip3 --version
```

Then, in the repository root folder:

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Next time you only need the second line (activate the venv).

Before a session, check that the Pixhawk runs PX4 1.17.0. If not, restore it: see the [recovery procedure](setup/setup-and-recovery.md#recovery-procedure).

## Run an experiment

1. Connect the Pixhawk to the computer: USB cable (use it for the measurements) or telemetry radio. The port is called `/dev/cu.usbmodem…` on macOS, `/dev/ttyACM…` on Linux and `COM…` on Windows.
2. Close other programs that use the Pixhawk port, e.g. QGroundControl or Mission Planner (only one program can use the port).
3. In the repository root folder, with the venv active:

   ```bash
   streamlit run scripts/experiment_app.py
   ```

   The app opens in the browser. The first time Streamlit asks for an email — just press Enter.

   To look at the data before recording, switch on **Live view** (last 30 s, nothing is saved).

4. Choose the experiment, location and port (number of runs and duration are already set from the plan). Press **Start**. The app reads the PX4 parameters, then records all runs one after another. E3 is done step by step: move the magnet, then press **Start step 2 of 6** and so on.
5. When the recording is done, look at the graphs and the numbers and pick a verdict. If something happened during the test (for example someone touched the table), write it in **Notes**. Then press **Save to report**.
6. Commit the new experiment folder.

To stop the app, press **Ctrl+C** in the terminal.

## What is saved

Every experiment creates `experiments/test_<name>_YYYY-MM-DD_HHMM/`. In the app you choose how many runs the experiment has (1–10; E3 has a fixed set of steps from the plan); each run gets its own subfolder:

```
test_gyro_YYYY-MM-DD_HHMM/
├── test_gyro_YYYY-MM-DD_HHMM.md    report with all results, graphs, verdict and notes
├── params.txt                      PX4 parameters read before the first run
├── <ID>_*.png                      graphs of the whole experiment (summary, histogram, ...)
├── run1/                           data (.csv) and graphs of run 1
├── run2/
└── ...
```

The report is filled in by the app. You only choose the **verdict** and write the **Notes** (observations, problems, changes to the method).

## Data (CSV columns)

Every CSV starts with `host_time` (computer time, s) and `time_usec` (Pixhawk time, µs), see [axes and time stamps](sensor-architecture.md#axes-and-time-stamps).

| Sensor    | Rate  | Columns                                                                                                                  |
| --------- | ----- | ------------------------------------------------------------------------------------------------------------------------ |
| IMU       | 50 Hz | `xacc yacc zacc` (m/s²), `xgyro ygyro zgyro` (rad/s), `xmag ymag zmag` (gauss)                                           |
| Barometer | 20 Hz | `pressure_hpa` (hPa), `temperature_c` (°C)                                                                               |
| GPS       | 10 Hz | `fix_type`, `lat lon` (degrees × 10⁷), `alt` (mm), `eph epv` (HDOP/VDOP × 100), `satellites_visible`, `h_acc v_acc` (mm) |

Units come from the MAVLink message definitions: IMU = [`HIGHRES_IMU`](https://mavlink.io/en/messages/common.html#HIGHRES_IMU),
barometer = [`SCALED_PRESSURE`](https://mavlink.io/en/messages/common.html#SCALED_PRESSURE), GPS = [`GPS_RAW_INT`](https://mavlink.io/en/messages/common.html#GPS_RAW_INT).
The app converts only the barometer data: temperature (0.01 °C → °C) and time (ms → µs).

PX4 1.17.0 does not send raw IMU data ([`RAW_IMU`](https://mavlink.io/en/messages/common.html#RAW_IMU) is not in its [list of MAVLink streams](https://github.com/PX4/PX4-Autopilot/tree/v1.17.0/src/modules/mavlink/streams)), so `HIGHRES_IMU` is used.

### GPS fix types

`fix_type` says if the GPS knows its position ([`GPS_FIX_TYPE`](https://mavlink.io/en/messages/common.html#GPS_FIX_TYPE)):

| `fix_type` | Name | Meaning |
| --- | --- | --- |
| 0 | No GPS | no GPS data |
| 1 | No fix | not enough satellites, position unknown |
| 2 | 2D fix | latitude and longitude, but no altitude |
| 3 | 3D fix | latitude, longitude and altitude (needs at least 4 satellites) |
| 4–8 | DGPS, RTK, … | 3D fix with extra corrections (in the GPS repeater room: 4 = DGPS/SBAS) |

Without a fix PX4 sends `h_acc` = 4294967295 (unknown).

For E5 the app calculates `east_m`, `north_m` (metres from the mean position of the run) and `h_acc_m` (`h_acc` / 1000). It uses only samples with a 3D fix or better (`fix_type` ≥ 3).

## Good to know

- The IMU data is from the IMU that PX4 uses at the moment (ICM-42688-P or BMI088, the report says which one). PX4 has already applied the calibration and removed the bias estimated by the EKF (see [What PX4 does with the data](sensor-architecture.md#what-px4-does-with-the-data-ekf)). For E3, set `EKF2_MAG_TYPE` to None before the test and back to Automatic after it.
- The app writes in the report if the GPS module is connected. PX4 uses only the magnetometer in the GPS module, so connect it for magnetometer experiments (see [sensor architecture](sensor-architecture.md#which-sensor-the-data-comes-from)).
- Over the telemetry radio, the IMU at 50 Hz may not fit through the link. For IMU experiments use the USB cable.

## Terms

Short forms and units used in the documents.

| Term | Meaning |
| --- | --- |
| IMU | Inertial measurement unit: a chip with a gyroscope and an accelerometer (here ICM-42688-P or BMI088) |
| EKF, EKF2 | Extended Kalman filter: the part of PX4 that combines all sensors to find the attitude, speed and position. It also finds the bias of the sensors |
| WGS84 | The coordinate system of GPS (latitude, longitude), the same as on normal maps |
| FRD | Front-right-down: the axes of the drone in PX4. X to the front, Y to the right, Z down |
| Bias | A small constant error of a sensor (it reads a bit too much or too little all the time) |
| PX4 | The flight software that runs on the Pixhawk |
| ArduPilot | Another flight software for the Pixhawk, not used in this project |
| FC | Flight controller, here the Pixhawk 6C |
| MAVLink | The message format between the Pixhawk and the computer (e.g. `HIGHRES_IMU`, `SCALED_PRESSURE`) |
| QGC | QGroundControl, the PC program to set up and calibrate PX4 |
| GPS | Global Positioning System: position from satellites |
| GNSS | Global navigation satellite system: GPS and the other satellite systems together |
| CEP | Circular error probable: a circle around the mean position that holds half of the GPS positions |
| DOP (HDOP, VDOP, PDOP, GDOP) | Dilution of precision: how well the satellites are spread over the sky. Spread out = small DOP = more exact position. HDOP for the horizontal position, VDOP for the height, PDOP for both, GDOP for both and the time. Below 2 is very good, above 10 is bad, 99.99 = no satellites |
| `h_acc` | The GPS's own estimate of its horizontal position error ("Position uncertainty" in [`GPS_RAW_INT`](https://mavlink.io/en/messages/common.html#GPS_RAW_INT), in mm; `h_acc_m` = in m). The GPS calculates it, it is not measured. PX4 sends it from the GPS driver ([source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/mavlink/streams/GPS_RAW_INT.hpp)). Bigger = worse |
| UBX | The binary message format of u-blox GPS modules. Every message: `B5 62`, class, id, length, data, checksum |
| RTCM | A standard format for GPS correction data. A base station (a second GPS at an exactly known place) sends how much the GPS is wrong right now. With it the position can be exact to a few centimetres |
| RTK, PPK | Ways to use the RTCM corrections: RTK live during the flight, PPK (post-processed kinematic) later, on the saved data |
| AGC | Automatic gain control: how much the GPS receiver amplifies the signal. A sudden change can mean interference |
| Jamming | Radio interference that makes it hard for the GPS to hear the satellites |
| SiK | The type of the telemetry radio (wireless link between the Pixhawk and the PC) |
| I2C, SPI, UART | Ways (buses) how chips talk to the Pixhawk processor |
| std | Standard deviation: how much the values jump around their mean. Used as the noise |
| OSR | Oversampling ratio: how many times the barometer measures before it gives one value |
| rad/s | Radians per second, the unit of the angular rate. 1 rad/s ≈ 57 °/s |
| g, µg | g = 9.807 m/s² (gravity). µg = one millionth of g |
| \|a\| | Total acceleration: √(X² + Y² + Z²) of the accelerometer, in m/s². When the Pixhawk is still, it is gravity (about 9.807 m/s²) |
| √Hz (in °/s/√Hz, µg/√Hz) | Datasheets give the noise "per √Hz". Multiplied by √(how many Hz of noise stay in the data) it gives the std |
| hPa, mbar | Units of air pressure. 1 hPa = 1 mbar. Near the ground 1 hPa ≈ 8.3 m of height |
| gauss | Unit of the magnetic field. The Earth's field is about 0.5 gauss |
| \|B\| | Total magnetic field (field strength): √(X² + Y² + Z²) of the magnetometer, in gauss |
| Heading | The direction the drone is facing, like a compass: 0° = north, 90° = east. Calculated from the magnetometer |

## Without the app

The same recording from the terminal (in `scripts`):

```bash
python sensor_capture.py --sensor imu --id test_gyro_YYYY-MM-DD_HHMM --minutes 0.5 --out ../experiments/test_gyro_YYYY-MM-DD_HHMM
```

`--sensor` is `imu`, `baro` or `gps`. For the telemetry radio add `--baud 57600`.

## Raw GPS data

Over MAVLink the app gets `GPS_RAW_INT`, which PX4 has already processed. To see the bytes that the GPS module itself sends, PX4 can save them into its log.

1. In QGroundControl → Parameters set:
   - `GPS_DUMP_COMM` = **Full communication**: PX4 saves every byte between the GPS and PX4 into the log (topic `gps_dump`). The default **Disable** saves nothing. The third option, **RTCM output (PPK)**, saves only correction data ([RTCM](#terms), for [PPK](#terms)), not the normal GPS messages. This project has no base station, so it is not used.
   - `GPS_SAT_INFO` = **1**: the GPS also sends NAV-SAT, a list of every satellite it sees with its signal strength. The default 0 does not send it.
   - `SDLOG_MODE` = **from boot until shutdown**: the log starts when the Pixhawk is switched on. With the default **when armed until disarm** there is no log on the table, because the drone is not armed.
2. **Tools → Reboot Vehicle**. The log starts.
3. Leave the drone on for about 3 minutes (outdoors or in the room with the GPS repeater, if a fix is needed).
4. **Tools → Reboot Vehicle** again, so the log is closed.
5. **Analyze Tools → Onboard Logs → Refresh**. Download the second newest log (the newest one started after the second reboot). QGroundControl saves it to `Documents/QGroundControl/Logs`.
6. Make a folder `experiments/test_gps_raw_YYYY-MM-DD_HHMM/` and move the `.ulg` file there.
7. In `scripts`, with the venv active:

   ```bash
   python gps_raw.py ../experiments/test_gps_raw_YYYY-MM-DD_HHMM/<log>.ulg
   ```

8. Set the parameters back: `GPS_DUMP_COMM` = **Disable**, `GPS_SAT_INFO` = **0**, `SDLOG_MODE` = **when armed until disarm**, then reboot.

The script makes these files next to the log:

| File | What is inside |
|---|---|
| `gps_messages.csv` | All bytes from the GPS, split into UBX messages, one message per row, in hex |
| `gps_raw.csv` | Position updates (NAV-PVT + NAV-DOP + NAV-STATUS): fix, satellites, lat, lon, `h_acc`, DOP |
| `gps_rf.csv` | MON-RF, about once per second: noise, jamming, antenna (not in `GPS_RAW_INT`) |
| `gps_sat.csv` | NAV-SAT: every satellite with its system, signal strength, elevation, azimuth and if it is used (only with `GPS_SAT_INFO` = 1) |
| `gps_raw.txt` | Summary: GPS module version and which messages it sent |

All messages are in `gps_messages.csv` as bytes, the same way they are in the log. The script decodes some of them into the other files:

| Message | What is inside | Decoded into | In `GPS_RAW_INT`? |
|---|---|---|---|
| NAV-PVT | Position, height, fix, satellites, `h_acc`, `v_acc` (10 per second) | `gps_raw.csv` | Yes |
| NAV-DOP | HDOP, VDOP, PDOP, GDOP | `gps_raw.csv` | Only HDOP and VDOP |
| NAV-STATUS | Time to first fix, time since the GPS started | `gps_raw.csv` | No |
| MON-RF | Noise, AGC, jamming indicator, antenna status (1 per second) | `gps_rf.csv` | No |
| NAV-SAT | Every satellite: system, signal strength (dB-Hz), elevation, azimuth, used or not (only with `GPS_SAT_INFO` = 1) | `gps_sat.csv` | No |
| MON-VER | Module firmware and which satellite systems it uses | `gps_raw.txt` | No |
| MON-HW, MON-HW2 | Hardware status | not decoded | No |
| ACK-ACK, ACK-NAK | The GPS answers to the settings PX4 sends at start | not decoded | No |

## Problems

| Message                                       | What to do                                                             |
| --------------------------------------------- | ---------------------------------------------------------------------- |
| `No heartbeat in 10 s`                        | Close QGroundControl, check the cable, unplug and plug in the Pixhawk. |
| `Resource busy` / `could not open port` | Another program uses the port. Quit QGroundControl and stop other scripts. |
| `No ports found`                              | Connect the Pixhawk and press **Refresh**.                             |
| `ver all` in the QGC console shows nothing, or `PreArm: ...` messages | The Pixhawk probably runs ArduPilot, not PX4. Restore PX4 1.17.0: see the [recovery procedure](setup/setup-and-recovery.md#recovery-procedure). |
| `running scripts is disabled on this system` (Windows) | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once in PowerShell, then activate the venv again. |
| `File does not exist` when starting Streamlit | Run the command from the repository root folder.   |
