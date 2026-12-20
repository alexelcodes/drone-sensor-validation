# Sensor measurement report

## Contents

- [1. Original measurement plan](#1-original-measurement-plan)
- [2. Sensor architecture](#2-sensor-architecture)
- [3. Measurement setup](#3-measurement-setup)
- [4. Measurement procedure](#4-measurement-procedure)
- [5. Raw measurement data](#5-raw-measurement-data)
- [6. Analysis software and source code](#6-analysis-software-and-source-code)
- [7. Graphs and calculated results](#7-graphs-and-calculated-results)
  - [7.1 E1 Gyroscope noise](#71-e1-gyroscope-noise)
  - [7.2 E2 Accelerometer noise](#72-e2-accelerometer-noise)
  - [7.3 E3 Magnetic interference](#73-e3-magnetic-interference)
  - [7.4 E4 Barometer stability](#74-e4-barometer-stability)
  - [7.5 E5 GPS position stability](#75-e5-gps-position-stability)
- [8. Degradation experiment](#8-degradation-experiment)
- [9. Observed sensor limitations](#9-observed-sensor-limitations)
- [10. Conclusion](#10-conclusion)

---

## 1. Original measurement plan

### 1.1 Objective

Goal: find out how good the data from the drone sensors is. Five sensor properties of the Pixhawk 6C and the M10 GPS module are tested while the Pixhawk lies still on a table. Full plan: [measurement plan](measurement-plan.md).

### 1.2 Research questions

- How noisy are the gyroscope and the accelerometer when the drone does not move? (E1, E2)
- From which distance does a magnet make the [heading](sensor-testing-guide.md#terms) wrong, and from which distance would PX4 notice it? (E3, also the degradation experiment)
- How stable is the height from the barometer when the drone does not move? (E4)
- How much does the GPS position move when the GPS module does not move? (E5)

### 1.3 Measured quantities

| Quantity                                    | Sensor / Source                                                    | Unit                                          | Expected range                                                                                                                                             |
| ------------------------------------------- | ------------------------------------------------------------------ | --------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Linear acceleration (X, Y, Z)               | Accelerometer (Pixhawk 6C [IMU](sensor-testing-guide.md#terms)) | m/s²                                          | Pixhawk flat and still: Z ≈ −9.807 (standard gravity, [PX4 calibrates to it](measurement-plan.md#e2-accelerometer-noise)), X and Y ≈ 0 |
| Angular rate (X, Y, Z)                      | Gyroscope (Pixhawk 6C IMU)                                         | [rad/s](sensor-testing-guide.md#terms)     | About 0 when still                                                                                                                                         |
| Magnetic field (X, Y, Z)                    | Magnetometer (IST8310 in the GPS module)                           | [gauss](sensor-testing-guide.md#terms) (G) | About 0.25–0.65 gauss (Earth's field); changes near a magnet                                                                                               |
| [Heading](sensor-testing-guide.md#terms) | Magnetometer (calculated from X and Y)                             | °                                             | Constant when still; changes near a magnet                                                                                                                 |
| Position (latitude, longitude)              | M10 [GNSS](sensor-testing-guide.md#terms) receiver              | degrees (°); m from the mean position         | Same point when still; half of the positions within about 2 m (datasheet [CEP](sensor-testing-guide.md#terms))                                          |
| Atmospheric pressure                        | Barometer (Pixhawk 6C)                                             | [hPa](sensor-testing-guide.md#terms)       | About 950–1050 hPa (depends on the weather); almost constant when still                                                                                    |
| Barometric altitude change                  | Barometer (Pixhawk 6C)                                             | m                                             | About 0.2 m up and down when still (datasheet noise 0.027 hPa)                                                                                             |

### 1.4 Planned test conditions

| Test                       | Condition                                                        |       Duration | Expected result                                                                                                                                                                                    |
| -------------------------- | ---------------------------------------------------------------- | -------------: | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| E1 Gyroscope noise         | Pixhawk flat and still on a table                                |      3 × 5 min | [Std](sensor-testing-guide.md#terms) ≤ 1.5 × datasheet                                                                                                                                          |
| E2 Accelerometer noise     | Pixhawk flat and still on a table                                |      3 × 5 min | Std ≤ 1.5 × datasheet, total acceleration [\|a\|](sensor-testing-guide.md#terms) = 9.807 ± 0.05 m/s²                                                                                            |
| E3 Magnetic interference   | 2 magnets on the edge at 40 / 20 / 10 / 5 cm from the GPS module | 6 steps × 30 s | At 40 cm heading change < 5° and field strength [\|B\|](sensor-testing-guide.md#terms) change < 0.2 gauss, the heading change grows when closer, and both come back after the magnet is removed |
| E4 Barometer stability     | Pixhawk still on a table, away from windows, doors and fans      |      3 × 5 min | Std ≤ 1.5 × datasheet (0.041 hPa, about 0.34 m)                                                                                                                                                    |
| E5 GPS position stability  | GPS module still, in the GPS repeater room or outdoors           |     3 × 10 min | 3D fix the whole time, [CEP](sensor-testing-guide.md#terms) ≤ 1.5 × datasheet (3.0 m)                                                                                                           |
| Degraded operation | E3, see [section 8](#8-degradation-experiment)                   |                |                                                                                                                                                                                                    |

### 1.5 Planned data collection

All data is recorded over USB with the experiment app ([sensor testing guide](sensor-testing-guide.md)) and saved as CSV:

- IMU and magnetometer: `HIGHRES_IMU`, 50 Hz
- Barometer: `SCALED_PRESSURE`, 20 Hz
- GPS: `GPS_RAW_INT`, 10 Hz

For every experiment the app also saves the PX4 parameters, a graph for each run (E3: one graph for all steps) and a short report.

---

## 2. Sensor architecture

### 2.1 System overview

| Component              | Model / Version                                                                                              | Purpose                                                                                                                                |
| ---------------------- | ------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| Flight controller      | Pixhawk 6C, PX4 1.17.0                                                                                       | Reads the sensors and sends the data as [MAVLink](sensor-testing-guide.md#terms) messages.                                          |
| Sensors in the Pixhawk | ICM-42688-P and BMI088 (accelerometer + gyroscope), MS5611 (barometer), IST8310 (magnetometer, switched off) | Measure acceleration, angular rate and air pressure. PX4 uses one of the two IMUs at a time.                                           |
| GPS module             | Holybro M10 GPS with IST8310 magnetometer                                                                    | Gives the position and the magnetic field. PX4 uses only this magnetometer (the one inside the Pixhawk is off).                        |
| Telemetry radio        | [SiK](sensor-testing-guide.md#terms) Telemetry Radio V3, 433 MHz                                          | Wireless MAVLink link. Not used for the measurements.                                                                                  |
| Computer               | Experiment app (Python, pymavlink), QGroundControl                                                           | The app records the data over USB. QGroundControl is used for setup and calibration.                                                   |
| Lidar                  | SLAMTEC RPLIDAR A1M8                                                                                         | Measures distances around it. Not connected to the Pixhawk and not used for the measurements (planned: TELEM2, see [3.2](#32-wiring)). |

More details: [sensor architecture](sensor-architecture.md).

### 2.2 Architecture diagram

```mermaid
flowchart LR
    subgraph P["Pixhawk 6C"]
        IMU["IMUs<br/>ICM-42688-P, BMI088<br/>accelerometer + gyroscope"]
        BARO["Barometer<br/>MS5611"]
        FC["PX4 1.17.0<br/>flight controller software"]
    end

    subgraph G["Holybro M10 GPS module"]
        GPS["GNSS receiver<br/>position and altitude"]
        MAG["Magnetometer<br/>IST8310"]
    end

    PC["Measurement computer<br/>experiment app (Python, pymavlink)<br/>QGroundControl"]
    RADIO["SiK Telemetry Radio V3<br/>433 MHz"]
    LIDAR["SLAMTEC RPLIDAR A1M8<br/>distance measurements"]

    IMU -->|SPI| FC
    BARO -->|I²C| FC
    GPS -->|"UART (GPS1 port)"| FC
    MAG -->|"I²C (GPS1 port)"| FC
    FC <-->|"USB, MAVLink"| PC
    FC <-->|"UART (TELEM1), MAVLink"| RADIO
    RADIO <-->|"433 MHz, MAVLink"| PC
    LIDAR -->|USB| PC

    classDef sensor fill:#dceeff,stroke:#2878b5,color:#111827
    classDef controller fill:#dbeafe,stroke:#1d4ed8,color:#111827
    classDef comm fill:#ede9fe,stroke:#7c3aed,color:#111827
    classDef computer fill:#ffedd5,stroke:#c2410c,color:#111827
    classDef other fill:#f3f4f6,stroke:#6b7280,color:#111827

    class IMU,BARO,GPS,MAG sensor
    class FC controller
    class RADIO comm
    class PC computer
    class LIDAR other
```

### 2.3 Communication interfaces

| Device                                         | Interface                                  | Protocol                | Data                                                                 |
| ---------------------------------------------- | ------------------------------------------ | ----------------------- | -------------------------------------------------------------------- |
| IMUs (ICM-42688-P, BMI088)                     | SPI, inside the Pixhawk                    | Chip-specific registers | acceleration, angular rate                                           |
| Barometer (MS5611)                             | I²C, inside the Pixhawk                    | Chip-specific registers | air pressure, temperature                                            |
| GPS receiver (M10)                             | UART, GPS1 port                            | u-blox (UBX)            | position, altitude, fix, satellites                                  |
| Magnetometer (IST8310 in the GPS module)       | I²C, GPS1 port                             | Chip-specific registers | magnetic field                                                       |
| Pixhawk → computer                             | USB                                        | MAVLink                 | Sensor measurements, `HIGHRES_IMU`, `SCALED_PRESSURE`, `GPS_RAW_INT` |
| Pixhawk → computer (not used for measurements) | UART (TELEM1, 57600 baud) → radio, 433 MHz | MAVLink                 | same messages as over USB                                            |

### 2.4 Data flow

Sensor → PX4 → MAVLink over USB → experiment app → CSV, graphs and report in `experiments/<ID>/`.

PX4 corrects the IMU and magnetometer data in two ways ([details](sensor-architecture.md#what-px4-does-with-the-data-ekf)):

- it applies the saved calibration (`CAL_*` parameters);
- it removes the bias found by the [EKF](sensor-testing-guide.md#terms). In E3 this was switched off for the magnetometer (`EKF2_MAG_TYPE` = None).

The barometer and GPS data are not changed.

---

## 3. Measurement setup

### 3.1 Hardware setup

- Pixhawk 6C with the M10 GPS module, connected to the computer by USB.
- E1, E2: the Pixhawk lies flat on a table. Nobody touches the table.
- E3: the Pixhawk and the GPS module lie flat on a table, the arrows on both point the same way. 2 neodymium disc magnets stacked (Ø10 mm, holding force 0.9 kg each, see [8.2](#82-degradation-method)), standing on the edge with the flat side towards the GPS module, and a ruler.
- E4: like E1, E2, away from windows, doors and fans.
- E5: the GPS module lies flat and still in the room with the GPS repeater (the signal comes from an antenna on the roof).

### 3.2 Wiring

![Wiring and power diagram](setup/wiring-diagram.svg)

### 3.3 Software setup

| Software                  | Version                                       | Purpose                                     |
| ------------------------- | --------------------------------------------- | ------------------------------------------- |
| PX4                       | 1.17.0                                        | Flight controller firmware                  |
| QGroundControl            | 5.1.5                                         | Configuration, calibration, MAVLink Console |
| Python                    | 3.14.7                                        | Experiment app and analysis                 |
| pymavlink                 | 2.4.50                                        | MAVLink communication                       |
| Streamlit                 | 1.64.0                                        | Experiment app in the browser               |
| numpy, pandas, matplotlib | see [`requirements.txt`](../requirements.txt) | Calculations and graphs                     |

### 3.4 Configuration

All settings: [`pixhawk6c_px4_1.17.0.params`](../baseline/pixhawk6c_px4_1.17.0.params). Only the calibration values depend on the individual board. The app also saves the parameters with every experiment (`params.txt`).

| Parameter        | Value         | Description                                                                                                                                                              |
| ---------------- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `SYS_AUTOSTART`  | 4015          | Airframe Holybro S500                                                                                                                                                    |
| `CAL_MAG0_PRIO`  | 75            | Magnetometer in the GPS module is used                                                                                                                                   |
| `CAL_MAG1_PRIO`  | 0             | Magnetometer inside the Pixhawk is off                                                                                                                                   |
| `EKF2_MULTI_IMU` | 3             | PX4 chooses itself which IMU it uses                                                                                                                                     |
| `IMU_INTEG_RATE` | 200           | PX4 averages the IMU data over 5 ms (200 Hz)                                                                                                                             |
| `EKF2_MAG_TYPE`  | 0 (Automatic) | Set to 5 (None) only during E3, so the EKF does not change the magnetometer data ([details](sensor-architecture.md#what-px4-does-with-the-data-ekf)) |

---

## 4. Measurement procedure

### 4.1 Preparation

1. Check that the Pixhawk has the baseline settings and is calibrated ([QGC](sensor-testing-guide.md#terms) → Vehicle Setup → Sensors).
2. Place the hardware as in [section 3.1](#31-hardware-setup) and connect the Pixhawk to the computer by USB. For E3 and E5 the GPS module must be connected.
3. E3 only: set `EKF2_MAG_TYPE` to None and restart the Pixhawk.
4. Close QGroundControl, because only one program can use the USB port.
5. Start the experiment app in the repository root folder (venv active): `streamlit run scripts/experiment_app.py`. The app opens in the browser.

### 4.2 Normal measurement procedure

1. In the app choose the port, the experiment and the location. The number of runs and the duration are already set from the plan.
2. Switch on **Live view** to see that the data comes (nothing is saved). E5: wait until Live view shows a 3D fix.
3. Press **Start**. The app checks the firmware (PX4 1.17.0) and the GPS module, saves the PX4 parameters (`params.txt`) and then records all runs one after another. Before each run it checks which sensor PX4 uses (for example which IMU).
4. E3 is done step by step: put the magnet at the next distance (or remove it), then press **Start step 2 of 6** and so on.
5. After the last run the app shows the graphs and the results. Choose the verdict, write in **Notes** what happened (for example that the table was bumped) and press **Save to report**.
6. E3 only: set `EKF2_MAG_TYPE` back to Automatic.

#### Measurement parameters

- Message rate: IMU 50 Hz, barometer 20 Hz, GPS 10 Hz
- Duration: 5 min per run (E3: 30 s per step, E5: 10 min per run)
- Number of repetitions: 3 runs (E3: 6 steps)
- Test condition: see [section 3.1](#31-hardware-setup)
- Experiment ID: `test_<sensor>_YYYY-MM-DD_HHMM`, for example `test_gyro_2026-11-10_1413`

### 4.3 Repetition

Each experiment has 3 runs with the same setup, recorded one after another. The runs are compared by:

- E1: mean and std per axis.
- E2: mean, std and peak-to-peak per axis, and the mean |a|.
- E3: one pass with 6 steps instead of 3 runs: baseline → 40 → 20 → 10 → 5 cm → baseline. The steps are compared by the heading change and the |B| change. The second baseline shows if the values come back after the magnet is removed.
- E4: std of the pressure.
- E5: CEP and fix type.

### 4.4 Safety and recovery

- Measurements are done only on the ground, without propellers. The drone is never armed. Full rules and risk register: [safety and risks](safety-and-risks.md).
- E3: the magnet is never closer than 5 cm to the GPS module.
- If a setting was changed by mistake, load the baseline parameter file again ([setup and recovery](setup/setup-and-recovery.md)).

---

## 5. Raw measurement data

### 5.1 Data format

One CSV file per run. `host_time` is the computer time, `time_usec` is the Pixhawk time ([axes and time stamps](sensor-architecture.md#axes-and-time-stamps)).

| Experiment | Columns used                                         | Unit                    |
| ---------- | ---------------------------------------------------- | ----------------------- |
| all        | `host_time`, `time_usec`                             | s, µs                   |
| E1         | `xgyro ygyro zgyro`                                  | rad/s                   |
| E2         | `xacc yacc zacc`                                     | m/s²                    |
| E3         | `xmag ymag zmag`                                     | gauss                   |
| E4         | `pressure_hpa`, `temperature_c`                      | hPa, °C                 |
| E5         | `lat lon`, `fix_type`, `satellites_visible`, `h_acc` | degrees × 10⁷, –, –, mm |

The files have more columns than used here (E1, E2 and E3 files have all IMU columns). All columns: [Data (CSV columns)](sensor-testing-guide.md#data-csv-columns).

### 5.2 Raw data example

First rows of the E1 CSV file [`test_gyro_2026-11-10_1413_run1.csv`](../experiments/test_gyro_2026-11-10_1413/run1/test_gyro_2026-11-10_1413_run1.csv) (only the gyroscope columns, rounded to 6 decimals):

| `time_usec` | `xgyro` (rad/s) | `ygyro` (rad/s) | `zgyro` (rad/s) |
| ----------- | --------------: | --------------: | --------------: |
| 62494472    |       -0.000350 |        0.000018 |        0.000825 |
| 62514380    |       -0.000174 |       -0.000496 |        0.000288 |
| 62534288    |       -0.000116 |        0.001127 |       -0.000823 |

All raw data (CSV) is in the experiment folders: [`experiments/`](../experiments/)

### 5.3 Data quality

Every CSV file was checked with a short Python script ([`check_data.py`](../scripts/check_data.py)) for lost samples, empty values and repeated time stamps. None were found. A lost sample would show as a gap of about two sample times (for example about 40 ms at 50 Hz). The largest gaps are shorter than that.

| Experiment | Samples per run                 | Rate  | Time between samples |
| ---------- | ------------------------------- | ----- | -------------------- |
| E1, E2     | 15 000 in 300 s                 | 50 Hz | 15–25 ms             |
| E3         | about 1 500 per step (30 s)     | 50 Hz | 9–30 ms              |
| E4         | about 6 000 in 300 s            | 20 Hz | 43–65 ms             |
| E5         | 5 991, 5 996 and 6 001 in 600 s | 10 Hz | 51–175 ms            |

Things to know about the data:

- E3: the magnetometer gives a new value only about 13 times per second, in between the last value is repeated. This is enough, because only the mean of each step is used.
- E5: all samples have a 3D fix. In run 1 the first 263 samples (about 26 s) have `fix_type` 3, all other samples have 4 (3D fix with extra corrections, see [GPS fix types](sensor-testing-guide.md#gps-fix-types)).

---

## 6. Analysis software and source code

### 6.1 Software

The experiment app records the data and does the analysis right after the runs. Programs and versions: see [section 3.3](#33-software-setup).

### 6.2 Source code

The code is in this repository, in the folder `scripts/`:

- [`experiment_app.py`](../scripts/experiment_app.py): the app (recording, calculations, graphs, verdict and report)
- [`sensor_capture.py`](../scripts/sensor_capture.py): reads the MAVLink messages and saves them to CSV
- [`check_data.py`](../scripts/check_data.py): checks the CSV files ([section 5.3](#53-data-quality))

### 6.3 Processing procedure

1. The app saves the MAVLink messages to CSV, one file per run.
2. It calculates extra values: |a| (E2), |B| and heading (E3), height change (E4), position in metres (E5).
3. It calculates the results (for example mean, std and CEP), compares them with the limits from the plan and draws the graphs.
4. It proposes a verdict by the rule in the plan. The verdict can be changed in the app.
5. It writes everything into the experiment report, for example [test_gyro_2026-11-10_1413](../experiments/test_gyro_2026-11-10_1413/test_gyro_2026-11-10_1413.md).

### 6.4 Reproducibility

Install the programs as in the [sensor testing guide](sensor-testing-guide.md#setup) and follow [section 4](#4-measurement-procedure). The CSV files are saved, so all numbers can be checked again.

---

## 7. Graphs and calculated results

### 7.1 E1 Gyroscope noise

**Data:** [test_gyro_2026-11-10_1413](../experiments/test_gyro_2026-11-10_1413/test_gyro_2026-11-10_1413.md)
3 runs × 5 min, `HIGHRES_IMU` at 50 Hz, Pixhawk still on a table. IMU used by PX4: ICM-42688-P.

**Summary graph:** the std of each axis in each run. Below the red line = OK, the dashed line is the datasheet value.

![Summary](../experiments/test_gyro_2026-11-10_1413/test_gyro_2026-11-10_1413_summary.png)

**Run graph (run 3):** the values over the whole run. The spikes at about 66 s and 106–108 s are the table bump.

![Run 3](../experiments/test_gyro_2026-11-10_1413/run3/test_gyro_2026-11-10_1413_run3.png)

**Histogram (all runs):** how often each noise value occurs. Bars along the bell curve = random noise.

![Histogram](../experiments/test_gyro_2026-11-10_1413/test_gyro_2026-11-10_1413_hist.png)

**Results:**

| Run | Axis | Mean (rad/s) | Std (rad/s) |
| --- | ---- | -----------: | ----------: |
| 1   | X    |    -0.000012 |    0.000513 |
| 1   | Y    |     0.000029 |    0.000609 |
| 1   | Z    |    -0.000004 |    0.000593 |
| 2   | X    |    -0.000005 |    0.000542 |
| 2   | Y    |     0.000010 |    0.000596 |
| 2   | Z    |     0.000004 |    0.000584 |
| 3   | X    |    -0.000002 |    0.000567 |
| 3   | Y    |     0.000002 |    0.000602 |
| 3   | Z    |    -0.000014 |    0.000573 |

**Comparison with the expected result:**

- Expected (from the [plan](measurement-plan.md#e1-gyroscope-noise)): Std not more than 1.5 × the datasheet value, so the limit is ICM-42688-P: 0.00073 rad/s, BMI088: 0.0037 rad/s. The mean should be close to 0, because PX4 removes the bias.
- Measured: std 0.000513–0.000609 rad/s, that is 1.05–1.25 × the expected std (0.00049 rad/s). All axes are below the limit in all runs. The mean is between −0.000014 and +0.000029 rad/s.
- Verdict: As expected

**Interpretation:** The gyroscope is a bit noisier than the datasheet says, but well below the limit, and all 3 runs are almost the same. The noise is random (the histogram is a bell curve). The table bump in run 3 is visible in the graph, but it hardly changes the std. So when the drone stands still, the gyroscope noise is OK.

### 7.2 E2 Accelerometer noise

**Data:** [test_accel_2026-11-20_1040](../experiments/test_accel_2026-11-20_1040/test_accel_2026-11-20_1040.md)
3 runs × 5 min, `HIGHRES_IMU` at 50 Hz, Pixhawk still on a table. IMU used by PX4: ICM-42688-P.

**Summary graph:** the std of each axis in each run. Each axis has its own limit (red line), below it = OK.

![Summary](../experiments/test_accel_2026-11-20_1040/test_accel_2026-11-20_1040_summary.png)

**Run graph (run 3):** the values over the whole run, with the short spike at about 218 s.

![Run 3](../experiments/test_accel_2026-11-20_1040/run3/test_accel_2026-11-20_1040_run3.png)

**Histogram (all runs):** how often each noise value occurs. Bars along the bell curve = random noise.

![Histogram](../experiments/test_accel_2026-11-20_1040/test_accel_2026-11-20_1040_hist.png)

**Results:**

| Run | Axis | Mean (m/s²) | Std (m/s²) | Peak-to-peak (m/s²) |
| --- | ---- | ----------: | ---------: | ------------------: |
| 1   | X    |     0.01217 |    0.00601 |             0.05032 |
| 1   | Y    |    -0.03240 |    0.00640 |             0.15351 |
| 1   | Z    |    -9.80570 |    0.00743 |             0.06726 |
| 2   | X    |     0.01237 |    0.00608 |             0.05908 |
| 2   | Y    |    -0.03222 |    0.00627 |             0.05329 |
| 2   | Z    |    -9.80634 |    0.00735 |             0.08101 |
| 3   | X    |     0.01254 |    0.00660 |             0.05760 |
| 3   | Y    |    -0.03215 |    0.00736 |             0.23150 |
| 3   | Z    |    -9.80652 |    0.00951 |             0.12174 |

**Comparison with the expected result:**

- Expected (from the [plan](measurement-plan.md#e2-accelerometer-noise)): Std not more than 1.5 × the datasheet value, so the limit is ICM-42688-P: X/Y 0.00956, Z 0.0103 m/s²; BMI088: 0.0338 m/s². |a| = 9.807 ± 0.05 m/s² (PX4 calibrates to standard gravity).
- Measured: std X 0.00601–0.00660, Y 0.00627–0.00736, Z 0.00735–0.00951 m/s², that is 0.94–1.39 × the expected std. All axes are below the limit in all runs. The mean total acceleration |a| is 9.80576–9.80659 m/s².
- Verdict: As expected

**Interpretation:** The accelerometer noise is about what the datasheet says and below the limit. Runs 1 and 2 are almost the same, in run 3 the Z noise is a bit higher during the whole run. The noise is random (the histogram is a bell curve). In every run there is one short spike, at about 218 s. So when the drone stands still, the accelerometer noise is OK.

### 7.3 E3 Magnetic interference

**Data:** [test_mag_2026-11-06_1741](../experiments/test_mag_2026-11-06_1741/test_mag_2026-11-06_1741.md)
6 steps × 30 s, `HIGHRES_IMU` at 50 Hz, `EKF2_MAG_TYPE` = None. Magnet: 2 neodymium discs (Ø10 mm, holding force 0.9 kg each) stacked, standing on the edge, flat side towards the GPS module. Compass calibrated: yes.

**Steps graph:** see [section 8](#83-results).

**Whole test:** the heading change and |B| over time, all steps one after another.

![Whole test](../experiments/test_mag_2026-11-06_1741/test_mag_2026-11-06_1741_timeline.png)

**Results:**

| Step     | Mean \|B\| (gauss) | \|B\| change (gauss) | Heading change (°) | Heading > 5° | \|B\| > 0.2 gauss |
| -------- | -----------------: | -------------------: | -----------------: | ------------ | ----------------- |
| baseline |             0.2740 |                    0 |                  0 | –            | –                 |
| 40 cm    |             0.2771 |              +0.0030 |               +2.6 | no           | no                |
| 20 cm    |             0.2770 |              +0.0030 |               +7.8 | yes          | no                |
| 10 cm    |             0.3411 |              +0.0671 |              +39.9 | yes          | no                |
| 5 cm     |             0.8987 |              +0.6247 |              +69.7 | yes          | yes               |
| baseline |             0.2734 |              −0.0007 |               +0.1 | no           | no                |

Changes are compared with the first baseline. The heading is calculated from the magnetometer X and Y (Pixhawk flat).

**Comparison with the expected result:**

- Expected (from the [plan](measurement-plan.md#e3-magnetic-interference)): At 40 cm the heading changes less than 5° and |B| less than 0.2 gauss. The closer the magnet, the bigger the heading change. After the magnet is removed, both are back within these limits.
- Measured: at 40 cm the heading changed +2.6° and the field strength |B| +0.003 gauss. The heading change grew at every step (+2.6° → +7.8° → +39.9° → +69.7°). At the second baseline: +0.1° and −0.0007 gauss.
- Verdict: As expected

**Interpretation:** The heading is already wrong from 20 cm, but |B| reaches the PX4 limit only at 5 cm. So a magnet can make the heading wrong before the PX4 field strength check would notice it. This is the "interesting deviation" defined in the [plan](measurement-plan.md#e3-magnetic-interference), more in [section 8](#8-degradation-experiment).

### 7.4 E4 Barometer stability

**Data:** [test_baro_2026-11-20_1245](../experiments/test_baro_2026-11-20_1245/test_baro_2026-11-20_1245.md)
3 runs × 5 min, `SCALED_PRESSURE` at 20 Hz, Pixhawk still on a table.

**Summary graph:** left: the std of each run, below the red line = OK. Right: the pressure over time (10 s average).

![Summary](../experiments/test_baro_2026-11-20_1245/test_baro_2026-11-20_1245_summary.png)

**Run graph (run 1):** top: the pressure and its 10 s average, the right axis shows it as a height change. Bottom: the barometer temperature.

![Run 1](../experiments/test_baro_2026-11-20_1245/run1/test_baro_2026-11-20_1245_run1.png)

**Results:**

| Run | Mean pressure (hPa) | Std (hPa) | Std (m of height) | Peak-to-peak (hPa) |
| --- | ------------------: | --------: | ----------------: | -----------------: |
| 1   |            981.3969 |    0.0331 |              0.28 |             0.2500 |
| 2   |            981.3889 |    0.0303 |              0.25 |             0.2200 |
| 3   |            981.3724 |    0.0284 |              0.24 |             0.1900 |

Std (m of height) = std × 8.3, because near the ground 1 hPa is about 8.3 m of height.

**Comparison with the expected result:**

- Expected (from the [plan](measurement-plan.md#e4-barometer-stability)): Std of the pressure not more than 1.5 × the datasheet value: 0.041 hPa (about 0.34 m of height).
- Measured: std 0.0284–0.0331 hPa, that is 1.05–1.23 × the datasheet value (0.027 hPa), about 0.24–0.28 m of height. Below the limit in all runs.
- Verdict: As expected

**Interpretation:** The barometer is a bit noisier than the datasheet says, but below the limit, and the 3 runs are almost the same. The noise is about 0.25 m of height. During a run the 10 s average slowly moved by up to about 0.7 m of height, without jumps. The barometer temperature rose from about 30 to 34 °C during the test. So for a short time the barometer height is good, but over a few minutes it can slowly move.

### 7.5 E5 GPS position stability

**Data:** [test_gps_2026-11-10_1717](../experiments/test_gps_2026-11-10_1717/test_gps_2026-11-10_1717.md)
3 runs × 10 min, `GPS_RAW_INT` at 10 Hz, GPS module still. Place: GPS repeater room.

**Summary graph:** the CEP of each run. Below the red line = OK.

![Summary](../experiments/test_gps_2026-11-10_1717/test_gps_2026-11-10_1717_summary.png)

**Position graph:** each run around its own mean position. The CEP circle should be inside the red one.

![Position, all runs](../experiments/test_gps_2026-11-10_1717/test_gps_2026-11-10_1717_position.png)

**Run graph (run 1):** the position, `h_acc`, the satellites and the fix type over time.

![Run 1](../experiments/test_gps_2026-11-10_1717/run1/test_gps_2026-11-10_1717_run1.png)

**Results:**

| Run | CEP (m) | × datasheet | Samples without 3D fix | Max distance (m) | `h_acc`, median (max) (m) | Satellites, mean (min) | PX4 would use the GPS |
| --- | ------: | ----------: | ---------------------: | ---------------: | ------------------------- | ---------------------- | --------------------: |
| 1   |    1.71 |       0.85× |                      0 |             7.36 | 0.29 (0.66)               | 21.6 (18)              |                 100 % |
| 2   |    1.98 |       0.99× |                      0 |             7.50 | 0.28 (0.66)               | 22.6 (18)              |                 100 % |
| 3   |    1.77 |       0.88× |                      0 |             6.58 | 0.21 (0.33)               | 22.6 (18)              |                 100 % |

[CEP](sensor-testing-guide.md#terms) = half of the positions are closer to the mean position than this. Fix type: see [GPS fix types](sensor-testing-guide.md#gps-fix-types) (3 or more = 3D fix). With the GPS repeater, the position is the position of the roof antenna.

**Comparison with the expected result:**

- Expected (from the [plan](measurement-plan.md#e5-gps-position-stability)): 3D fix the whole time. CEP not more than 1.5 × the datasheet value: 3.0 m.
- Measured: CEP 1.71–1.98 m, that is 0.85–0.99 × the datasheet value (2 m). 3D fix the whole time in all runs. PX4 would use the GPS 100 % of the time. The CEP is measured around the mean position of each run, not against the true position, so the comparison with the datasheet value is only a rough reference.
- Verdict: As expected

**Interpretation:** Half of the positions are within about 2 m of the mean, about the datasheet value, and the 3 runs are similar. But in every run the position sometimes moved more than 5 m away (up to 7.5 m). In runs 1 and 2 it came back after 12–63 s, in run 3 this happened at the end of the run. During the whole test [`h_acc`](sensor-testing-guide.md#terms) stayed at 0.17–0.66 m, so the GPS did not show that the position was worse. So the spread is OK, but the position can move a few metres without any warning.

**Extra run outdoors (observation, not part of the plan):** [test_gps_2026-11-27_1222](../experiments/test_gps_2026-11-27_1222/test_gps_2026-11-27_1222.md), 1 × 10 min outdoors, under open sky but next to a building in a city area. The data came over the telemetry radio (2–3 m, through a thick window), so only about 1 position per second was recorded instead of 10. CEP 7.8 m (5.5 m without the first minute), max distance 31 m. [`h_acc`](sensor-testing-guide.md#terms) was only 0.8 m (max 1.9 m), so PX4 would have used the GPS 100 % of the time. It shows the same problem as in the repeater room, only bigger.

Two more outdoor tests on another day at a stadium (open area) ([test_gps_2026-12-03_1145](../experiments/test_gps_2026-12-03_1145/test_gps_2026-12-03_1145.md): 2 × 10 min, [test_gps_2026-12-03_1216](../experiments/test_gps_2026-12-03_1216/test_gps_2026-12-03_1216.md): 3 × 3 min) gave a CEP of about 1 m (max 3.8 m), and `h_acc` was below 0.5 m. So outdoors the result changed a lot between the two days (CEP 7.8 m next to a building, about 1 m at the stadium), but in both cases `h_acc` was smaller than the real spread.

**Run graph (outdoor run):** the position moves by tens of metres (north from −30 to +13 m), while `h_acc` stays between 0.3 and 1.9 m.

![Outdoor run](../experiments/test_gps_2026-11-27_1222/run1/test_gps_2026-11-27_1222_run1.png)

---

## 8. Degradation experiment

### 8.1 Objective

The degradation experiment is [E3](#73-e3-magnetic-interference). A magnet is brought closer to the magnetometer to find the distance where the heading becomes wrong, and the distance where PX4 would treat the magnetometer as bad.

### 8.2 Degradation method

Two magnets (stacked, standing on the edge) are put at 40, 20, 10 and 5 cm from the GPS module, 30 s per step. Before and after that, 30 s with no magnet (baseline). Details: [measurement plan](measurement-plan.md#6-degradation-experiment).

**Magnet:**

- Material: neodymium (NdFeB), disc shape, Ø10 mm
- Holding force: 0.9 kg each (seller data)
- Product: Clas Ohlson 31-1467 (pack of 10)
- Used: 2 magnets stacked, standing on the edge, flat side towards the GPS module
- Distance: measured with a ruler from the edge of the GPS module to the magnets
- Measured effect: the |B| change was 0.003 gauss at 40 cm, 0.067 gauss at 10 cm and 0.62 gauss at 5 cm. From 10 cm to 5 cm it grew about 9 times, close to the 8 times expected for a small magnet (the field gets about 8 times stronger when the distance is halved).

First 1 magnet and then 2 magnets lying flat were used, but the heading changed less than 5°, because their field went mostly up and down. So the 2 magnets were put on the edge, with the flat side towards the GPS module. The plan was updated.

### 8.3 Results

| Limit                                                                        | First distance over the limit |
| ---------------------------------------------------------------------------- | ----------------------------- |
| Heading change > 5° (heading is wrong)                                       | 20 cm (+7.8°)                 |
| Field strength \|B\| change > 0.2 gauss (PX4 would treat the magnetometer as bad) | 5 cm (+0.62 gauss)            |

Recovery (second baseline back within the limits): yes (+0.1°, −0.0007 gauss)

**Steps graph:** the heading change and the |B| change at each step. Inside the green band = within the limit (5° and 0.2 gauss). The heading leaves the band at 20 cm, |B| only at 5 cm.

![Steps](../experiments/test_mag_2026-11-06_1741/test_mag_2026-11-06_1741_steps.png)

### 8.4 Interpretation

At 20 cm and 10 cm the heading is already wrong, but the field strength still looks normal. The magnetometer sees the magnet already at 20 cm, but its data looks as if the drone turned, not like a disturbance. The PX4 check looks at the field strength. A magnet first changes the direction of the field, and the strength changes a lot only when the magnet is very close.

Limit of this test: with `EKF2_MAG_TYPE` = None the PX4 check was not active. So the result shows where the change reaches the PX4 limit. It does not show that PX4 really stopped using the magnetometer.

---

## 9. Observed sensor limitations

| Limitation                                  | What was seen                                                                                                                                                                        | What it means                                                                                                                           | Severity |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| PX4 removes the bias                        | PX4 subtracts the EKF bias before it sends `HIGHRES_IMU` ([details](sensor-architecture.md#what-px4-does-with-the-data-ekf))                                     | The real offset and slow drift of the gyroscope and the accelerometer cannot be seen                                                    | Medium   |
| IMU data is averaged over 5 ms              | `IMU_INTEG_RATE` = 200 Hz, the data is sent at 50 Hz                                                                                                                                 | Noise faster than about 100 Hz cannot be seen                                                                                           | Low      |
| The EKF takes a magnet as bias              | Even on the ground the EKF learned part of the magnet's field as bias and removed it ([details](sensor-architecture.md#what-px4-does-with-the-data-ekf))         | Part of the magnet's effect would be hidden. In E3 this was switched off (`EKF2_MAG_TYPE` = None)                                       | Low      |
| PX4 may not notice a wrong heading          | In E3 the heading was wrong from 20 cm. The field strength changed enough for the PX4 check only at 5 cm ([E3](#73-e3-magnetic-interference))                                        | From 20 to 5 cm the heading can be wrong, and the PX4 check sees nothing. This was not tested with PX4, because the check was off in E3 | Medium   |
| How the magnet is turned matters            | A magnet lying flat hardly changed the heading, on the edge it changed it a lot ([8.2](#82-degradation-method))                                                                      | The effect depends on how the magnet is turned, not only on the distance                                                                | Medium   |
| E5 uses raw GPS                             | `GPS_RAW_INT` comes straight from the GPS module ([E5](#75-e5-gps-position-stability))                                                                                               | It shows the GPS module alone, not the position PX4 calculates                                                                          | Low      |
| `h_acc` stays small when the position jumps | In E5 the position was sometimes more than 5 m from the mean (max 7.5 m), but [`h_acc`](sensor-testing-guide.md#terms) was only 0.17–0.66 m ([E5](#75-e5-gps-position-stability)) | PX4 would still trust the GPS when it was more than 5 m off                                                                             | High     |
| True position not known                     | The real position of the roof antenna is not known                                                                                                                                   | Only the spread (CEP) is measured, not the real accuracy                                                                                | Medium   |
| Short GPS runs                              | E5: 3 × 10 min, the datasheet value is from 24 h ([E5](#75-e5-gps-position-stability))                                                                                               | Slow GPS errors are only partly seen                                                                                                    | Medium   |

Severity:

- **High:** the data shows a wrong value that PX4 does not notice.
- **Medium:** something important for the research question cannot be measured, or the result depends on it.
- **Low:** known, but almost no effect on the results.

---

## 10. Conclusion

_How well can this embedded system determine its physical state, and
what are the important limitations of the sensors used to do so?_

### 10.1 Main findings

Overall, the drone knows its state quite well when it stands still. In all five experiments the sensors worked about as well as their datasheets say. The gyroscope and the accelerometer are very quiet, so the drone can tell well how it is turned and tilted. But PX4 removes their bias before it sends the data, so their real drift could not be measured.

The weak points are the heading and the GPS. A magnet made the heading wrong already from 20 cm, while the PX4 field strength check would notice it only at 5 cm ([E3](#73-e3-magnetic-interference)). The GPS position was usually within about 2 m, but sometimes it moved more than 5 m away (up to 7.5 m), and the GPS still said its error was below 0.7 m ([E5](#75-e5-gps-position-stability)). The barometer height is noisy by about 0.25 m and slowly moved by up to about 0.7 m in 5 min ([E4](#74-e4-barometer-stability)).

All tests were done indoors with the drone standing still, so they do not show how the sensors work in flight.

### 10.2 Research questions

| Research Question                                                                                           | Result                                                                                                                                                                                                                                                                                                               |
| ----------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| How noisy are the gyroscope and the accelerometer when the drone does not move? (E1, E2)                    | Both are about as noisy as the datasheet says and below the limit. Gyroscope: std about 0.03 °/s, 1.05–1.25 × the expected value ([E1](#71-e1-gyroscope-noise)). Accelerometer: std about 0.006–0.01 m/s², 0.94–1.39 × the expected value ([E2](#72-e2-accelerometer-noise))                                         |
| From which distance does a magnet make the heading wrong, and from which distance would PX4 notice it? (E3) | The heading is wrong (more than 5°) from 20 cm. The PX4 field strength check (\|B\| change > 0.2 gauss) would notice the magnet only at 5 cm ([E3](#73-e3-magnetic-interference))                                                                                                                                    |
| How stable is the height from the barometer when the drone does not move? (E4)                              | When the drone stands still, the height from the barometer jumps up and down by about 0.25 m (std, below the limit). In 5 min it can also slowly change by up to about 0.7 m ([E4](#74-e4-barometer-stability))                                                                                                      |
| How much does the GPS position move when the GPS module does not move? (E5)                                 | Half of the positions are within 1.7–2.0 m of the mean position (CEP), about the datasheet value. But in all runs the position was sometimes more than 5 m away (max 7.5 m), while the GPS's own error estimate [`h_acc`](sensor-testing-guide.md#terms) stayed below 0.7 m ([E5](#75-e5-gps-position-stability)) |

### 10.3 Recommendations

1. Repeat E3 with `EKF2_MAG_TYPE` = Automatic to see what PX4 really does with a magnet. Try other magnet positions and repeat it a few times.
2. Measure the GPS outdoors at a place with a known position, to get the real accuracy, not only the spread. Use longer runs.
3. Do not trust the GPS only by `h_acc`: the position can be several metres off while `h_acc` is small.
4. Log the raw sensor data in the onboard log (ULog) to see the real bias and drift of the gyroscope and the accelerometer.
5. Repeat the tests on another Pixhawk 6C to see how much individual boards differ.
6. Repeat the tests with the drone moving or with vibration, closer to real flight.
