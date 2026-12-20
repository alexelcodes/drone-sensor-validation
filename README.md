# Drone sensor validation (Pixhawk 6C / PX4)

**How well does a drone know its own state, and where does that knowledge fail without the flight controller noticing?**

Bench tests of the five navigation sensors of a Pixhawk 6C flight controller running PX4 1.17.0: gyroscope, accelerometer, magnetometer, barometer and GPS. Every pass criterion was derived from a datasheet or from the PX4 source code and fixed *before* the data was recorded. Every number in this repository can be traced back to raw CSV data.

## Key findings

- **The IMU and the barometer work as specified.** Gyroscope and accelerometer noise is 0.94–1.39 × the datasheet value. The barometer height is noisy by about 0.25 m, but it can also slowly drift by up to 0.7 m within 5 minutes.
- **A magnet can turn the heading wrong long before PX4 notices.** The heading was off by more than 5° with a magnet at 20 cm, but the change of the field strength reached the PX4 check limit only at 5 cm.
- **The GPS can be several metres off while it reports sub-metre accuracy.** Half of the positions were within 1.7–2.0 m (as in the datasheet), but the position sometimes jumped up to 7.5 m away while the receiver's own error estimate `h_acc` stayed below 0.7 m, so PX4 would have kept trusting it.

**Magnet test (E3).** The heading (top) leaves the ±5° band already at 20 cm, but the field strength (bottom) crosses the PX4 limit of 0.2 gauss only at 5 cm. After the magnet is removed, both return to the baseline.

![E3: heading change and field strength change at each magnet distance](experiments/test_mag_2026-11-06_1741/test_mag_2026-11-06_1741_steps.png)

**GPS test (E5).** Positions of three 10-minute runs around their mean, with the measured CEP (dark circle), the datasheet value (dashed, 2 m) and the limit (red, 3 m). Most positions stay inside, but every run has excursions of 5–7.5 m.

![E5: GPS positions of three runs around their mean](experiments/test_gps_2026-11-10_1717/test_gps_2026-11-10_1717_position.png)

## Documentation

Read in this order:

| | Document | What is in it |
| --- | --- | --- |
| 1 | [Sensor architecture](docs/sensor-architecture.md) | which sensors the Pixhawk has, how the data reaches the computer, what PX4 does with it |
| 2 | [Measurement plan](docs/measurement-plan.md) | each experiment: what is measured and why, conditions, amount of data, pass criteria and their sources |
| 3 | **[Sensor report](docs/sensor-report.md)** | **the main report:** setup, procedure, data quality, all results with graphs, [degradation experiment](docs/sensor-report.md#8-degradation-experiment), [limitations](docs/sensor-report.md#9-observed-sensor-limitations), [conclusions](docs/sensor-report.md#10-conclusion) |
| 4 | [Experiments](experiments/) | index of all experiments; each folder has the raw CSV data, graphs, PX4 parameters and a report |

Reference: [sensor testing guide](docs/sensor-testing-guide.md) (how to run the app, CSV columns, terms) · [setup and recovery](docs/setup/setup-and-recovery.md) · [bring-up checklist](docs/setup/bring-up-checklist.md) · [manual sensor check](docs/setup/manual-sensor-check.md) · [safety and risks](docs/safety-and-risks.md)

## Why

A flight controller makes every decision from its sensor data, so the quality of that data sets the limit for everything the drone does. Datasheets give typical values under ideal conditions; the real numbers depend on the board, the firmware settings and the environment. And PX4 does not pass the sensor data on unchanged: it calibrates it, removes estimated biases and decides by its own checks which data it trusts.

So the goal was not only to measure noise, but to answer: *how well can this embedded system determine its physical state, and what are the important limitations of the sensors it uses to do so?*

## Setup

| | |
| --- | --- |
| Flight controller | Pixhawk 6C (Holybro S500 V2 kit), PX4 1.17.0 |
| Sensors | ICM-42688-P and BMI088 (accelerometer + gyroscope), MS5611 (barometer), Holybro M10 GPS with IST8310 magnetometer |
| Connection | USB (MAVLink) for the measurements, SiK 433 MHz telemetry radio for the outdoor GPS runs |
| Software | QGroundControl 5.1.5, Python 3.14, pymavlink, Streamlit, pandas, NumPy, Matplotlib, pyulog |

```mermaid
flowchart TB
    subgraph BENCH["On the bench"]
        direction LR
        S["Sensors<br/>IMU · magnetometer · barometer · GPS"] --> FC["Pixhawk 6C<br/>PX4 1.17.0"]
        FC -.->|"onboard log"| LOG[("ULog<br/>on SD card")]
    end
    subgraph PC["On the computer"]
        direction LR
        APP["Test app<br/>(Streamlit)"] --> DATA[("Raw CSV<br/>+ PX4 parameters")] --> OUT["Statistics, graphs,<br/>verdict, report"]
    end
    BENCH -->|"MAVLink over USB or radio"| PC
```

All tests were done on the ground, without propellers; the drone was never armed. Wiring, firmware and parameters: [setup and recovery](docs/setup/setup-and-recovery.md).

## Method: what the conclusions are based on

**1. Plan first, data second.** Every experiment was planned in the [measurement plan](docs/measurement-plan.md) with the same 10 questions (what, why, which sensor, what changes, what stays the same, how much data and why…), and the pass criterion was written down before the real data was recorded.

**2. Limits from sources, not from the data.**

| Experiment | Pass criterion | Where it comes from |
| --- | --- | --- |
| E1 Gyroscope noise | std ≤ 0.00073 rad/s | ICM-42688-P noise density 0.0028 °/s/√Hz × √100 Hz (PX4 averages the IMU over 5 ms, `IMU_INTEG_RATE` = 200) × 1.5 |
| E2 Accelerometer noise | std ≤ 0.0096 (X, Y) / 0.0103 (Z) m/s², \|a\| = 9.807 ± 0.05 m/s² | same conversion from the ICM-42688-P datasheet × 1.5; PX4 calibrates to standard gravity |
| E3 Magnetic interference | heading change < 5° and \|B\| change < 0.2 gauss at 40 cm, full recovery | 5°: a clearly wrong direction for a drone (a choice); 0.2 gauss: the PX4 field strength check `EKF2_MAG_CHK_STR` |
| E4 Barometer stability | std ≤ 0.041 hPa (≈ 0.34 m) | MS5611 noise at OSR 1024 (the setting PX4 uses) 0.027 hPa × 1.5 |
| E5 GPS position stability | 3D fix all the time, CEP ≤ 3.0 m | Holybro M10 accuracy 2.0 m CEP × 1.5; PX4 GPS checks `EKF2_REQ_FIX`, `EKF2_REQ_NSATS`, `EKF2_REQ_EPH` |

Why 1.5 ×: datasheets give typical, not maximum values, the board adds some noise, and the conversion to the measured bandwidth is approximate. Every source (datasheets, PX4 source code v1.17.0, MAVLink definitions, NIST) is linked in the [plan](docs/measurement-plan.md#7-references).

**3. Knowing what PX4 does to the data.** `HIGHRES_IMU` arrives with the EKF bias already removed, so the noise can be measured but the slow drift cannot. The EKF would also learn part of a magnet's field as bias, so it was switched off for the magnetometer during E3 (`EKF2_MAG_TYPE` = None). `SCALED_PRESSURE` and `GPS_RAW_INT` come unchanged from the sensors. Details: [sensor architecture](docs/sensor-architecture.md#what-px4-does-with-the-data-ekf).

**4. Repeatable and checkable.** Each noise test has 3 runs under the same conditions; E3 starts and ends with a baseline without the magnet. Before each experiment the app saves all PX4 parameters. All CSV files were checked for lost samples, gaps, empty values and repeated time stamps ([data quality](docs/sensor-report.md#53-data-quality)): none were found.

## The test app

To make the tests easy to run and to repeat exactly, I built a browser app with Streamlit ([`experiment_app.py`](scripts/experiment_app.py)):

- finds the Pixhawk, checks that it runs PX4 1.17.0 and which IMU and magnetometer PX4 uses, and saves all parameters;
- shows a live view before recording, then records all runs of an experiment (E3 step by step);
- calculates the statistics (std, peak-to-peak, |a|, |B| and heading, CEP, PX4 GPS checks) and draws the graphs;
- compares the results with the limits from the plan, proposes a verdict and writes a Markdown report into the experiment folder;
- also works with the PX4 SITL simulator.

Every experiment report in [`experiments/`](experiments/) was generated this way. How to use it: [sensor testing guide](docs/sensor-testing-guide.md).

## Results

| Experiment | Result | Verdict | Details |
| --- | --- | --- | --- |
| E1 Gyroscope noise, 3 × 5 min | std 0.00051–0.00061 rad/s (≈ 0.03 °/s), 1.05–1.25 × datasheet | as expected | [analysis](docs/sensor-report.md#71-e1-gyroscope-noise) · [data](experiments/test_gyro_2026-11-10_1413/test_gyro_2026-11-10_1413.md) |
| E2 Accelerometer noise, 3 × 5 min | std 0.0060–0.0095 m/s², 0.94–1.39 × datasheet; \|a\| 9.806 m/s² | as expected | [analysis](docs/sensor-report.md#72-e2-accelerometer-noise) · [data](experiments/test_accel_2026-11-20_1040/test_accel_2026-11-20_1040.md) |
| E3 Magnetic interference, 40 → 5 cm | heading +2.6° (40 cm), +7.8° (20 cm), +39.9° (10 cm), +69.7° (5 cm); \|B\| change over 0.2 gauss only at 5 cm; full recovery | as expected, with the deviation the plan looked for | [analysis](docs/sensor-report.md#73-e3-magnetic-interference) · [data](experiments/test_mag_2026-11-06_1741/test_mag_2026-11-06_1741.md) |
| E4 Barometer stability, 3 × 5 min | std 0.028–0.033 hPa ≈ 0.24–0.28 m; slow drift up to 0.7 m | as expected | [analysis](docs/sensor-report.md#74-e4-barometer-stability) · [data](experiments/test_baro_2026-11-20_1245/test_baro_2026-11-20_1245.md) |
| E5 GPS position stability, 3 × 10 min | CEP 1.71–1.98 m, 3D fix 100 %; jumps up to 7.5 m while `h_acc` ≤ 0.66 m | as expected | [analysis](docs/sensor-report.md#75-e5-gps-position-stability) · [data](experiments/test_gps_2026-11-10_1717/test_gps_2026-11-10_1717.md) |

Extra outdoor GPS runs confirmed the `h_acc` problem: next to a building the CEP was 7.8 m with jumps up to 31 m while `h_acc` stayed at most 1.9 m; in an open area the CEP was about 1 m. See the [experiment index](experiments/).

**Conclusion.** Standing still, the drone knows its state well: all five sensors performed close to their datasheets. The weak points are the ones the flight controller cannot see by itself: a magnetic disturbance that looks like a turn rather than a fault, and a GPS position that moves by metres while the receiver reports it as accurate. Full discussion: [sensor report → conclusion](docs/sensor-report.md#10-conclusion).

## Limitations

- The drone did not move, so the results do not show the sensors under vibration or in flight.
- The true position of the GPS antenna was not known: the spread (CEP) was measured, not the absolute accuracy; GPS runs were 10 minutes, the datasheet value is from 24 hours.
- PX4 removes the IMU bias before sending the data, so gyroscope and accelerometer drift could not be measured.
- In E3 the PX4 magnetometer check was not active (`EKF2_MAG_TYPE` = None): the test shows where the change reaches the PX4 limit, not that PX4 really rejected the data.

All limitations with their severity: [sensor report → observed limitations](docs/sensor-report.md#9-observed-sensor-limitations).

## Next steps

1. Repeat E3 with the EKF magnetometer fusion on, to see what PX4 really does with a magnet.
2. Measure GPS at a surveyed point and over longer runs, to get the real accuracy, not only the spread.
3. Log the raw IMU data in the onboard log (ULog) to measure the bias and drift that PX4 hides in `HIGHRES_IMU`.
4. Repeat the tests on another board, and with vibration or motion closer to real flight.

## Repository structure

```
├── docs/
│   ├── sensor-architecture.md    sensors, interfaces, data flow, what PX4 does with the data
│   ├── measurement-plan.md       plan of E1–E5 with pass criteria and sources
│   ├── sensor-report.md          main report: results, limitations, conclusions
│   ├── sensor-testing-guide.md   how to run the experiments, CSV columns, terms
│   ├── safety-and-risks.md       safety rules and risk register
│   └── setup/                    bring-up checklist, manual sensor check, setup and recovery, wiring diagram
├── experiments/                  one folder per experiment: raw CSV, graphs, PX4 parameters, report
├── scripts/                      test app, data capture, data checks, raw GPS decoding, bring-up scripts
├── baseline/                     reference PX4 parameters and the first bring-up captures
└── requirements.txt
```

## Running it

Needs Python 3.14 (the pinned library versions do not install on older Python).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run scripts/experiment_app.py
```

Recording needs a Pixhawk (USB or telemetry radio) or the PX4 SITL simulator. Without hardware, all results can still be checked from the CSV files in [`experiments/`](experiments/), for example with [`check_data.py`](scripts/check_data.py). Step by step: [sensor testing guide](docs/sensor-testing-guide.md).
