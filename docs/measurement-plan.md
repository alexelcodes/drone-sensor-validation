# Measurement plan

## 1. System block diagram

```mermaid
flowchart TB
    Q["Physical quantity"] --> S["Sensor"]
    S --> FC["Pixhawk 6C (PX4 1.17.0)"]
    FC -->|"USB, MAVLink"| PC["Measurement computer (experiment app)"]
    PC --> D["Experiment folder: CSV, graph, report"]
```

Sensors, interfaces and update rates: see [sensor-architecture.md](sensor-architecture.md).

## 2. Hardware setup

- Wiring and power: see the diagram below.
- Bench setup for indoor tests: Pixhawk connected to the computer by USB.
- GPS setup: room with the GPS repeater, or outdoors under open sky (see [E5](#e5-gps-position-stability)).

![Wiring and power diagram](setup/wiring-diagram.svg)

## 3. What can be measured

| Sensor | Data in the app | Rate | Note |
| --- | --- | --- | --- |
| Gyroscope (ICM-42688-P or BMI088) | `xgyro ygyro zgyro`, [rad/s](sensor-testing-guide.md#terms) | 50 Hz | the [IMU](sensor-testing-guide.md#terms) that PX4 uses at the moment. Via `HIGHRES_IMU` |
| Accelerometer (ICM-42688-P or BMI088) | `xacc yacc zacc`, m/s² | 50 Hz | the IMU that PX4 uses at the moment. Via `HIGHRES_IMU` |
| Magnetometer (IST8310) | `xmag ymag zmag`, [gauss](sensor-testing-guide.md#terms) | 50 Hz | in the GPS module (the internal one is off). Via `HIGHRES_IMU`  |
| Barometer (MS5611) | `pressure_hpa`, `temperature_c` | 20 Hz | |
| GPS (Holybro M10) | `lat lon alt`, fix type, satellites, accuracy | 10 Hz | needs the GPS repeater room or open sky for a fix |

Data is recorded with the experiment app, see the [sensor testing guide](sensor-testing-guide.md).

All IMU data comes from `HIGHRES_IMU`; units are from the [MAVLink message definitions](https://mavlink.io/en/messages/common.html#HIGHRES_IMU).

## 4. Measurement table

| Experiment | Sensor | Quantity | Recorded data | Duration / samples | Result |
| --- | --- | --- | --- | --- | --- |
| [E1 Gyroscope noise](#e1-gyroscope-noise) | IMU used by PX4 | angular rate | X/Y/Z gyro | 3 × 5 min | summary graph, graph per run, histogram, mean/std table |
| [E2 Accelerometer noise](#e2-accelerometer-noise) | IMU used by PX4 | linear acceleration | X/Y/Z accel, total acceleration [\|a\|](sensor-testing-guide.md#terms) | 3 × 5 min | summary graph, graph per run, histogram, mean/std/peak-to-peak table |
| [E3 Magnetic interference](#e3-magnetic-interference) (also the degradation experiment) | IST8310 in the GPS module | magnetic field, [heading](sensor-testing-guide.md#terms) | X/Y/Z mag, distance | baseline + 40, 20, 10, 5 cm + baseline, 30 s each | change of the heading and of the field strength [\|B\|](sensor-testing-guide.md#terms) for each distance, table |
| [E4 Barometer stability](#e4-barometer-stability) | MS5611 | air pressure, height | pressure, temperature | 3 × 5 min | summary graph, graph per run, mean/std/peak-to-peak table |
| [E5 GPS position stability](#e5-gps-position-stability) | Holybro M10 GPS | position | position, fix type, satellites, accuracy | 3 × 10 min | summary graph, position graph of all runs, [CEP](sensor-testing-guide.md#terms) table |

The table is a short summary. Details of each experiment are in [section 5](#5-experiment-details).

## 5. Experiment details

### E1 Gyroscope noise

1. **What will be measured?** The angular rate from the gyroscope: how fast the Pixhawk turns around each axis (X, Y, Z), in rad/s (1 rad/s ≈ 57 °/s). The Pixhawk does not move, so the right value is 0; the mean and the standard deviation (noise) per axis are measured.
2. **Why is it interesting?** The drone adds up the gyroscope values over time to know how it is tilted. The noise is added up too, so the tilt slowly goes wrong: less noise is better. Only the noise is measured: PX4 removes the slow drift from `HIGHRES_IMU` itself (see the note below), and the accuracy while turning would need a turntable.
3. **Which sensor?** The IMU that PX4 uses at the moment (ICM-42688-P or BMI088, PX4 picks one itself; the app writes which one in the report). Message `HIGHRES_IMU`.
4. **Equipment and software?** Pixhawk 6C, USB cable, computer with the experiment app.
5. **How is the hardware arranged?** Pixhawk flat on a table. Nobody touches the table during the recording.
6. **What is changed?** Nothing. The same test is repeated 3 times to see if the results are similar.
7. **What stays the same?** Pixhawk position, USB connection, room, message rate (50 Hz).
8. **How much data?** 3 runs × 5 min at 50 Hz (about 15 000 samples per run, 45 000 in total). The real number of samples and the real rate are calculated with the computer clock (`host_time`, see [time](sensor-architecture.md#axes-and-time-stamps)). *Why 50 Hz:* each value is already the average over 5 ms (`IMU_INTEG_RATE` = 200 Hz in the [saved PX4 parameters](../baseline/pixhawk6c_px4_1.17.0.params)). 50 Hz is a choice. *Why 5 min:* with 15 000 values of random noise the std is known to about ±1 % ([NIST](https://itl.nist.gov/div898/handbook/prc/section2/prc231.htm)). *Why 3 runs:* to see if the result repeats. This is a choice.
9. **What data is recorded?** CSV with time and X/Y/Z angular rate, plus the graphs and report from the app.
10. **How are results shown?** Graphs: the [std](sensor-testing-guide.md#terms) of each run with the datasheet value and the limit, X, Y, Z over time, and one histogram for all runs. A table with the mean and std per axis for each run.

PX4 removes the gyro bias (found by the [EKF](sensor-testing-guide.md#terms)) before it sends `HIGHRES_IMU` ([source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/mavlink/streams/HIGHRES_IMU.hpp)). So the mean is the value after PX4, and slow drift cannot be measured from this data. The correction stays almost the same during a run, so it does not change the noise ([details](sensor-architecture.md#what-px4-does-with-the-data-ekf)).

**Expected result:** Std not more than 1.5 × the datasheet value, so the limit is ICM-42688-P: 0.00073 rad/s, BMI088: 0.0037 rad/s. The mean should be close to 0, because PX4 removes the bias.

| IMU | Noise from the datasheet | Expected std | Limit (1.5×) |
| --- | --- | --- | --- |
| ICM-42688-P | 0.0028 °/s/[√Hz](sensor-testing-guide.md#terms) ([TDK](https://www.farnell.com/datasheets/3045877.pdf)) | 0.00049 rad/s | 0.00073 rad/s |
| BMI088 | 0.014 °/s/√Hz ([Bosch](https://www.bosch-sensortec.com/media/boschsensortec/downloads/product_flyer/bst-bmi088-fl000.pdf)) | 0.0024 rad/s | 0.0037 rad/s |

How the expected std is found: the datasheet gives the noise per √Hz. Each `HIGHRES_IMU` value is the average over 5 ms (`IMU_INTEG_RATE` = 200 Hz in the [saved PX4 parameters](../baseline/pixhawk6c_px4_1.17.0.params)), so about 100 Hz of noise stays in the data: std ≈ datasheet value × √100 = datasheet value × 10.

Why 1.5×: the datasheet gives a typical value, not a maximum, the board adds a bit of noise, and the ×10 calculation is only approximate. This limit is a choice.

**Verdict:** As expected if the std is below the limit on all axes. Otherwise Deviation.

**Interesting deviation:** One axis much noisier than the others, big differences between the 3 runs, or spikes (for example the table was touched).

### E2 Accelerometer noise

1. **What will be measured?** The acceleration on each axis (X, Y, Z) in m/s² and the total |a| = √(X² + Y² + Z²). The Pixhawk does not move, so it only measures gravity: Z ≈ −9.81 m/s², X and Y ≈ 0. The mean and the std (noise) of each axis and the mean |a| are measured.
2. **Why is it interesting?** The accelerometer tells the drone where "down" is. PX4 uses this to correct the slow tilt drift of the gyroscope ([E1](#e1-gyroscope-noise)). Noise or a wrong gravity value gives a wrong tilt. For the position the error grows fast: a constant error of 0.01 m/s² gives 0.5 m after 10 s and 18 m after 60 s.
3. **Which sensor?** The IMU that PX4 uses at the moment (ICM-42688-P or BMI088, PX4 picks one itself; the app writes which one in the report). Message `HIGHRES_IMU`.
4. **Equipment and software?** Pixhawk 6C, USB cable, computer with the experiment app.
5. **How is the hardware arranged?** Pixhawk flat on a table, away from fans, doors and people walking. Nobody touches the table during the recording.
6. **What is changed?** Nothing. The same test is repeated 3 times to see if the results are similar.
7. **What stays the same?** Pixhawk position, USB connection, room, message rate (50 Hz), PX4 parameters and calibration.
8. **How much data?** 3 runs × 5 min at 50 Hz (about 15 000 samples per run, 45 000 in total). The real number of samples and the real rate are calculated with the computer clock (`host_time`, see [time](sensor-architecture.md#axes-and-time-stamps)). *Why 50 Hz, 5 min and 3 runs:* the same as in [E1](#e1-gyroscope-noise).
9. **What data is recorded?** CSV with time and X/Y/Z acceleration (m/s²), plus the graphs and report from the app.
10. **How are results shown?** Graphs: the std of each run with the datasheet value and the limits, X, Y, Z over time, and one histogram for all runs. A table with the mean and std per axis and the mean |a| for each run.

PX4 also removes the accelerometer bias (found by the EKF) before it sends `HIGHRES_IMU`, so the mean is the value after PX4. Like for the gyroscope, the correction stays almost the same during a run ([details](sensor-architecture.md#what-px4-does-with-the-data-ekf)).

**Expected result:** Std not more than 1.5 × the datasheet value, so the limit is ICM-42688-P: X/Y 0.00956, Z 0.0103 m/s²; BMI088: 0.0338 m/s². |a| = 9.807 ± 0.05 m/s² (PX4 calibrates to standard gravity).

| IMU | Noise from the datasheet | Expected std | Limit (1.5×) |
| --- | --- | --- | --- |
| ICM-42688-P | X/Y 65 [µg](sensor-testing-guide.md#terms)/√Hz, Z 70 µg/√Hz ([TDK](https://www.farnell.com/datasheets/3045877.pdf)) | X/Y 0.0064 m/s², Z 0.0069 m/s² | X/Y 0.00956 m/s², Z 0.0103 m/s² |
| BMI088 | 230 µg/√Hz ([Bosch](https://www.bosch-sensortec.com/media/boschsensortec/downloads/product_flyer/bst-bmi088-fl000.pdf)) | 0.0226 m/s² | 0.0338 m/s² |

How the expected std is found: the same way as in [E1](#e1-gyroscope-noise): std ≈ datasheet value × √100 Hz = datasheet value × 10. The datasheet gives the noise in µg (1 µg = one millionth of g), so it is multiplied by 9.807 to get m/s². The 1.5× limit is chosen for the same reasons as in E1.

Why 9.807 and not the local gravity (about 9.82 m/s²): PX4 calibrates the accelerometer to standard gravity, 9.80665 m/s² ([source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/commander/accelerometer_calibration.cpp)). ±0.05 m/s² is a choice. It allows for the small difference to local gravity and for calibration errors.

**Verdict:** As expected if the std is below the limit on all axes and the mean |a| is within 9.807 ± 0.05 m/s². Otherwise Deviation.

**Interesting deviation:** One axis much noisier than the others (for example Z from table vibrations), big differences between the 3 runs, spikes (for example the table was touched), or |a| clearly different from 9.807 m/s² (calibration problem).

### E3 Magnetic interference

1. **What will be measured?** The magnetic field (X, Y, Z and the field strength |B| = √(X² + Y² + Z²)) and the heading while a magnet is brought closer to the GPS module step by step. For each step: how much the heading changed (°) and how much |B| changed (gauss), compared with the start (no magnet).
2. **Why is it interesting?** The drone uses the magnetometer to know which way it points (heading). A magnet or metal near the magnetometer gives a wrong heading, so the drone can fly in a wrong direction. This is also the degradation experiment (see [section 6](#6-degradation-experiment)).
3. **Which sensor?** IST8310 in the GPS module, message `HIGHRES_IMU`. The internal magnetometer is switched off, so the GPS module must be connected.
4. **Equipment and software?** Pixhawk 6C with the GPS module, USB cable, computer with the experiment app, 2 neodymium disc magnets stacked (Clas Ohlson 31-1467: Ø10 mm, holding force 0.9 kg each), ruler.
5. **How is the hardware arranged?** Pixhawk and GPS module flat on a table, away from other metal and electronics. The arrows on the GPS module and on the Pixhawk point the same way. The magnets stand on the edge, with the flat side towards the GPS module (lying flat, they hardly change the heading). They always come from the same side, at the same height. The distance is measured with the ruler from the edge of the GPS module to the magnets. Never closer than 5 cm: steel parts can get magnetized. Before the test: calibrate the compass in [QGC](sensor-testing-guide.md#terms), then set `EKF2_MAG_TYPE` to None and restart (see below).
6. **What is changed?** The distance of the magnet: no magnet (baseline) → 40 → 20 → 10 → 5 cm → no magnet (baseline again). Each step halves the distance, because the field of a magnet gets about 8 times stronger when the distance is halved.
7. **What stays the same?** Pixhawk and GPS module position, the magnet and how it is turned, the side it comes from, room, message rate (50 Hz), 30 s per step.
8. **How much data?** 6 steps × 30 s at 50 Hz (about 1 500 samples per step, 9 000 in total). The magnet is put in place before each step is started, so the recording starts after the movement. *Why 50 Hz:* the magnetic field comes in the same message as the IMU data (`HIGHRES_IMU`), so the rate is the same as in E1 and E2. *Why 30 s per step:* this is a choice. Only the mean of each step is needed, and the whole test takes only about 3 min. *Why no repeats:* the second baseline is the repeat check: it must give the same values as the first one.
9. **What data is recorded?** CSV with time and X/Y/Z magnetic field (gauss) for each step, plus the graphs and report from the app.
10. **How are results shown?** Graphs: the heading change and the |B| change at each step with the limits (5° and 0.2 gauss), and |B| and heading over the whole test. A table with the |B| change and the heading change for each step.

Heading is calculated from the magnetometer: heading = atan2(−y, x), possible because the Pixhawk lies flat (axes: see [sensor architecture](sensor-architecture.md#axes-and-time-stamps)). Only the change from the first baseline is used, so it does not matter where north is.

With the normal setting, the EKF takes part of the magnet's field as bias within about a minute and removes it from the data. So during E3 `EKF2_MAG_TYPE` is set to **None** (the EKF does not use the magnetometer) and back to **Automatic** after the test ([details](sensor-architecture.md#what-px4-does-with-the-data-ekf)).

**Expected result:** At 40 cm the heading changes less than 5° and |B| less than 0.2 gauss. The closer the magnet, the bigger the heading change. After the magnet is removed, both are back within these limits.

The two limits:

- **Heading: 5°.** This is a choice: for a drone, 5° is already a clearly wrong direction.
- **|B|: 0.2 gauss.** This is the limit of PX4 itself: if the field strength is more than 0.2 gauss away from the expected value, PX4 treats the magnetometer data as bad (`EKF2_MAG_CHK_STR` = 0.2 gauss, [source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/ekf2/module.yaml), the same in the [saved PX4 parameters](../baseline/pixhawk6c_px4_1.17.0.params)). Here the change is compared with the baseline.

**Verdict:** As expected if at 40 cm both changes are below the limits, the heading change gets bigger as the magnet comes closer, and at the second baseline both are back below the limits. Otherwise Deviation.

**Interesting deviation:** The heading changes more than 5° while |B| changes less than 0.2 gauss (the heading is wrong, but PX4 would not notice). A clear change already at 40 cm, or values that do not come back after the magnet is removed (something got magnetized).

### E4 Barometer stability

1. **What will be measured?** The air pressure ([hPa](sensor-testing-guide.md#terms)) and the barometer temperature (°C) while the Pixhawk lies still. From the pressure the app also calculates the height change (m). For each run: how much the pressure jumps up and down (std).
2. **Why is it interesting?** The drone uses the barometer to know its height. If the pressure changes while the drone stands still, the drone thinks that it goes up or down.
3. **Which sensor?** MS5611 (barometer inside the Pixhawk), message `SCALED_PRESSURE`.
4. **Equipment and software?** Pixhawk 6C, USB cable, computer with the experiment app.
5. **How is the hardware arranged?** Pixhawk flat on a table, away from windows, doors and fans (moving air changes the pressure). Nobody touches the table, and if possible nobody opens doors or windows during the recording.
6. **What is changed?** Nothing. The same test is repeated 3 times to see if the results are similar.
7. **What stays the same?** Pixhawk position and height, room, USB connection, message rate (20 Hz).
8. **How much data?** 3 runs × 5 min at 20 Hz (about 6 000 samples per run, 18 000 in total). The real number of samples and the real rate are calculated with the computer clock (`host_time`, see [time](sensor-architecture.md#axes-and-time-stamps)). *Why 20 Hz:* this is a choice. *Why 5 min:* with 6 000 values of random noise the std is known to about ±2 % ([NIST](https://itl.nist.gov/div898/handbook/prc/section2/prc231.htm)). *Why 3 runs:* the same as in [E1](#e1-gyroscope-noise).
9. **What data is recorded?** CSV with time, pressure (hPa) and temperature (°C), plus the graphs and report from the app.
10. **How are results shown?** Graphs: the std of each run with the datasheet value and the limit, and the pressure, height change and temperature over time. A table with the mean and std for each run.

Height change from pressure: near the ground 1 hPa is about 8.3 m of height.

`SCALED_PRESSURE` comes straight from the barometer, PX4 does not change it ([source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/mavlink/streams/SCALED_PRESSURE.hpp)). So, unlike E1 and E2, nothing is removed from the data.

The air pressure in a room can also change slowly by itself (weather, ventilation). This makes the std bigger, although the sensor is fine. So the graphs also show the 10 s average: if it slowly goes up or down, this is written in the notes.

**Expected result:** Std of the pressure not more than 1.5 × the datasheet value: 0.041 hPa (about 0.34 m of height).

| Sensor | Noise from the datasheet ([OSR](sensor-testing-guide.md#terms) 1024) | Expected std | Limit (1.5×) |
| --- | --- | --- | --- |
| MS5611 | 0.027 [mbar](sensor-testing-guide.md#terms) = 0.027 hPa ([TE, copy](https://git.ipng.ch/pim/mgos_i2c_mock/raw/commit/61dfa8032288be5370a981cbccac54923cd77ee5/doc/baro/amsys.en.ms5611_01ba03.pdf)) | 0.027 hPa (about 0.22 m) | 0.041 hPa (about 0.34 m) |

How the expected std is found: the MS5611 measures the pressure many times and gives the average as one value. How many times is set by OSR (oversampling ratio). More times = less noise, but the chip works longer and gets warmer, and a warm chip gives wrong values. The datasheet gives the noise for each OSR: 256 → 0.065 mbar, 1024 → 0.027 mbar, 4096 → 0.012 mbar. PX4 uses OSR 1024, so that the chip does not heat up too much ([source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/drivers/barometer/ms5611/MS5611.hpp)). So the value for 1024 is used. It is already the noise of one value, so no ×10 like for the IMU.

Why 1.5×: the datasheet gives a typical value, not a maximum, and the board can add a bit of noise. This limit is a choice, like in [E1](#e1-gyroscope-noise).

This is the barometer temperature, not the room temperature. It can slowly go up while the board warms up. It is shown, but has no limit.

**Verdict:** As expected if the std is below the limit in all runs. Otherwise Deviation (look at the 10 s average: a slow change of the room pressure also makes the std bigger). If the pressure jumps during a run (for example a door was opened), the run is Inconclusive: write it in the notes and repeat the run.

**Interesting deviation:** Std much bigger than the datasheet value, big differences between the 3 runs, jumps (doors, windows), or a slow change of the pressure (weather).

### E5 GPS position stability

1. **What will be measured?** The GPS position (latitude, longitude), fix type and number of satellites while the GPS module does not move. For each run: how much the position moves around (CEP, see below) and if the fix stays 3D the whole time.
2. **Why is it interesting?** The drone uses GPS to know where it is, for example to hold its position or to fly back home. Even when the drone stands still, the GPS position moves around. The spread shows how exactly the drone can know its position.
3. **Which sensor?** Holybro M10 GPS module (u-blox M10 receiver), message `GPS_RAW_INT`.
4. **Equipment and software?** Pixhawk 6C with the GPS module, laptop with the experiment app, USB cable.
5. **How is the hardware arranged?** In the room with the GPS repeater (it sends the GPS signal from an antenna on the roof). If there is no fix there, outdoors under open sky. The GPS module lies flat and does not move. With the repeater, the position is the position of the roof antenna.
6. **What is changed?** Nothing. The same test is repeated 3 times to see if the results are similar.
7. **What stays the same?** Place, position of the GPS module, message rate (10 Hz).
8. **How much data?** 3 runs × 10 min at 10 Hz (about 6 000 samples per run). Start recording only when the Live view shows `fix_type` 3 or more (see [GPS fix types](sensor-testing-guide.md#gps-fix-types)). *Why 10 min:* this is a choice. It is longer than the other runs, but much shorter than the 24 h used for the datasheet value (see below). *Why 10 Hz:* the GPS module gives a new position about 10 times per second (update rates in [sensor architecture](sensor-architecture.md)), so every position is recorded. *Why 3 runs:* the same as in [E1](#e1-gyroscope-noise).
9. **What data is recorded?** CSV with time, position, fix type, satellites and accuracy, plus the graphs and report from the app.
10. **How are results shown?** Graphs: the CEP of each run, the positions of each run, and east, north, `h_acc`, satellites and fix type over time. A table with the CEP, samples without a 3D fix, `h_acc`, satellites and the PX4 check for each run.

`GPS_RAW_INT` comes straight from the GPS module, PX4 does not change it ([source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/mavlink/streams/GPS_RAW_INT.hpp)).

CEP (circular error probable): a circle around the mean position that holds half of all positions. The app finds it as the median distance of the positions from the mean position. GPS datasheets give the accuracy as CEP, so the measured CEP can be compared with the datasheet.

**Expected result:** 3D fix the whole time. CEP not more than 1.5 × the datasheet value: 3.0 m.

| GPS | Accuracy from the datasheet | Limit (1.5×) |
| --- | --- | --- |
| Holybro M10 | 2.0 m CEP ([Holybro](https://holybro.com/products/m10-gps)) | 3.0 m CEP |

What the datasheet value means: u-blox measures the M10 accuracy over 24 hours with a strong signal from enough satellites (for example the [MAX-M10S datasheet](https://content.u-blox.com/sites/default/files/MAX-M10S_DataSheet_UBX-20035208.pdf): "CEP, 50%, 24 hours static"). Holybro does not say which M10 module is inside, so the Holybro value (2.0 m) is used.

Why 1.5×: the conditions here are worse than in the datasheet (the signal comes through the repeater, the GPS module is not in open sky). The limit is a choice, like in [E1](#e1-gyroscope-noise).

Second check (PX4): PX4 uses the GPS only if it has a 3D fix, at least 6 satellites and its own estimate of the position error (`h_acc`, see [Terms](sensor-testing-guide.md#terms)) is 3 m or less (`EKF2_REQ_FIX`, `EKF2_REQ_NSATS`, `EKF2_REQ_EPH` in the saved PX4 parameters). A bigger `h_acc` means a worse position. The report shows how much of the time PX4 would use the GPS.

Only the spread can be measured, not the real accuracy: the true position of the antenna is not known, so it is not known how far the mean position is from it. A 10 min run also sees only a short part of the slow GPS errors.

**Verdict:** As expected if the fix is 3D the whole time and the CEP is below the limit in all runs. Otherwise Deviation. If there is no 3D fix at all, the run is Inconclusive: go outdoors and repeat.

**Interesting deviation:** The fix is lost, the position jumps by many metres, or the 3 runs are very different.

## 6. Degradation experiment

The degradation experiment is [E3 Magnetic interference](#e3-magnetic-interference).

- **Sensor:** magnetometer (IST8310 in the GPS module)
- **Normal condition:** no magnet near the GPS module (baseline at the start and at the end)
- **Degraded condition:** 2 magnets (stacked, on the edge) at 40 → 20 → 10 → 5 cm from the GPS module
- **Safety:** no propellers, the Pixhawk lies on a table, the magnet is never closer than 5 cm
- **What is measured:** the heading change (°) and the |B| change (gauss) at each distance
- **When is the effect significant?** When the heading changes more than 5° (the heading is wrong), and when |B| changes more than 0.2 gauss (PX4 would treat the magnetometer as bad). The result is the first distance where each of this happens.
- **Recovery:** at the second baseline (magnet removed) the heading and |B| must be back within the limits. If not, something got magnetized and the compass must be calibrated again.

## 7. References

Sources used in this plan:

- [TDK ICM-42688-P datasheet](https://www.farnell.com/datasheets/3045877.pdf)
- [Bosch BMI088 product flyer](https://www.bosch-sensortec.com/media/boschsensortec/downloads/product_flyer/bst-bmi088-fl000.pdf)
- [TE MS5611 datasheet (copy)](https://git.ipng.ch/pim/mgos_i2c_mock/raw/commit/61dfa8032288be5370a981cbccac54923cd77ee5/doc/baro/amsys.en.ms5611_01ba03.pdf)
- [Holybro M10 GPS](https://holybro.com/products/m10-gps)
- [u-blox MAX-M10S datasheet](https://content.u-blox.com/sites/default/files/MAX-M10S_DataSheet_UBX-20035208.pdf)
- [PX4 source code v1.17.0](https://github.com/PX4/PX4-Autopilot/tree/v1.17.0)
- [Saved PX4 parameters](../baseline/pixhawk6c_px4_1.17.0.params)
- [MAVLink messages](https://mavlink.io/en/messages/common.html)
- [NIST: confidence interval for the standard deviation](https://itl.nist.gov/div898/handbook/prc/section2/prc231.htm)
