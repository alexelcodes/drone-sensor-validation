# Manual sensor verification

Performed via QGC MAVLink Console (`listener <topic>`), 2026-09-22.

## Procedure

1. Connect Pixhawk to the computer (direct USB).
2. Open QGroundControl → **Analyze Tools → MAVLink Console**.
3. In the console, run the command shown for each sensor below.
4. Copy the raw output as-is.

---

## Magnetometer (IST8310)

**Command:** `listener sensor_mag`

```
TOPIC: sensor_mag 2 instances

Instance 0:
 sensor_mag
    timestamp: 371923056 (0.016085 seconds ago)
    timestamp_sample: 371922099 (957 us before timestamp)
    device_id: 396809 (Type: 0x06, I2C:1 (0x0E))
    x: 0.25530
    y: -0.31590
    z: -0.16212
    temperature: nan
    error_count: 0

Instance 1:
 sensor_mag
    timestamp: 371930844 (0.017453 seconds ago)
    timestamp_sample: 371929902 (942 us before timestamp)
    device_id: 396321 (Type: 0x06, I2C:4 (0x0C))
    x: -0.46590
    y: 0.24242
    z: -0.20530
    temperature: nan
    error_count: 1
```

Two instances reported — I2C:1 (0x0E) is the magnetometer in the GPS module, I2C:4 (0x0C) is inside the Pixhawk (found by unplugging the GPS module).

---

## Accelerometer

**Command:** `listener sensor_accel`

```
TOPIC: sensor_accel 2 instances

Instance 0:
 sensor_accel
    timestamp: 3688122676 (0.002358 seconds ago)
    timestamp_sample: 3688122633 (43 us before timestamp)
    device_id: 6946826 (Type: 0x6A, SPI:1 (0x00))
    x: -0.12210
    y: 0.17058
    z: -9.60853
    temperature: 34.62500
    error_count: 0
    clip_counter: [0, 0, 0]
    samples: 2

Instance 1:
 sensor_accel
    timestamp: 3688139606 (0.000798 seconds ago)
    timestamp_sample: 3688139507 (99 us before timestamp)
    device_id: 2490378 (Type: 0x26, SPI:1 (0x00))
    x: -0.01149
    y: 0.18219
    z: -9.75661
    temperature: 35.50121
    error_count: 0
    clip_counter: [0, 0, 0]
    samples: 10
```

Two instances reported — corresponds to the two accel/gyro chips confirmed earlier via `dmesg` (BMI088 and ICM-42688-P), both on SPI bus 1.

---

## Gyroscope

**Command:** `listener sensor_gyro`

```
TOPIC: sensor_gyro 2 instances

Instance 0:
 sensor_gyro
    timestamp: 3761369916 (0.001986 seconds ago)
    timestamp_sample: 3761369822 (94 us before timestamp)
    device_id: 6684682 (Type: 0x66, SPI:1 (0x00))
    x: -0.00248
    y: -0.00887
    z: -0.03231
    temperature: nan
    error_count: 0
    clip_counter: [0, 0, 0]
    samples: 3

Instance 1:
 sensor_gyro
    timestamp: 3761384583 (0.000549 seconds ago)
    timestamp_sample: 3761384493 (90 us before timestamp)
    device_id: 2490378 (Type: 0x26, SPI:1 (0x00))
    x: -0.00953
    y: -0.02318
    z: -0.00042
    temperature: 35.47705
    error_count: 0
    clip_counter: [0, 0, 0]
    samples: 10
```

Two instances reported, matching the two accel/gyro chips (BMI088 and ICM-42688-P). Values close to zero on all axes, consistent with the drone stationary.

---

## Barometer (MS5611)

**Command:** `listener sensor_baro`

```
TOPIC: sensor_baro
 sensor_baro
    timestamp: 3780110826 (0.001369 seconds ago)
    timestamp_sample: 3780110244 (582 us before timestamp)
    device_id: 4028193 (Type: 0x3D, I2C:4 (0x77))
    pressure: 102082.00000
    temperature: 37.56000
    error_count: 0
```

Pressure 102082 Pa (= 1020.82 hPa), within normal atmospheric range. `device_id` matches MS5611 on I2C bus 4, address 0x77, as confirmed earlier via `dmesg`.

---

## GPS (M10)

**Command:** `listener sensor_gps`

```
TOPIC: sensor_gps
 sensor_gps
    timestamp: 679084709 (0.004891 seconds ago)
    timestamp_sample: 0
    latitude_deg: 0.000000
    longitude_deg: 0.000000
    altitude_msl_m: -17.000000
    altitude_ellipsoid_m: 0.000000
    time_utc_usec: 0
    device_id: 10813445 (Type: 0xA5, SERIAL:0 (0x00))
    s_variance_m_s: 999.00006
    c_variance_rad: 3.14159
    eph: 4294967.50000
    epv: 3810984.75000
    hdop: 99.99000
    vdop: 99.99000
    noise_per_ms: 97
    jamming_indicator: 8
    vel_m_s: 0.00000
    vel_n_m_s: 0.00000
    vel_e_m_s: 0.00000
    vel_d_m_s: 0.00000
    cog_rad: 0.00000
    timestamp_time_relative: 0
    system_error: 0
    heading: nan
    heading_offset: 0.00000
    heading_accuracy: 0.00000
    rtcm_injection_rate: 0.00000
    automatic_gain_control: 0
    fix_type: 0
    jamming_state: 0
    spoofing_state: 1
    authentication_state: 0
    vel_ned_valid: False
    satellites_used: 0
    selected_rtcm_instance: 0
    rtcm_crc_failed: False
    rtcm_msg_used: 0
```

Antenna connected, tested indoors — `fix_type: 0`, no valid fix.

---

## Which sensors PX4 uses

`sensor_mag`, `sensor_accel` and `sensor_gyro` show all sensors. These commands show which one PX4 uses.

### Without the GPS module

**Command:** `listener sensor_mag`

```
TOPIC: sensor_mag
 sensor_mag
    timestamp: 600851105 (0.005363 seconds ago)
    timestamp_sample: 600850163 (942 us before timestamp)
    device_id: 396321 (Type: 0x06, I2C:4 (0x0C))
    x: -0.18333
    y: 0.11363
    z: -0.39015
    temperature: nan
    error_count: 0
```

**Command:** `listener vehicle_magnetometer`

```
TOPIC: vehicle_magnetometer
 vehicle_magnetometer
    timestamp: 655658667 (0.109768 seconds ago)
    timestamp_sample: 655657681 (986 us before timestamp)
    device_id: 396321 (Type: 0x06, I2C:4 (0x0C))
    magnetometer_ga: [-0.06455, -0.21317, 0.04879]
    calibration_count: 3
```

Only the magnetometer inside the Pixhawk (`396321`) is found, and PX4 uses it.

### With the GPS module (Pixhawk restarted after connecting it)

**Command:** `listener sensor_mag`

```
TOPIC: sensor_mag 2 instances

Instance 0:
 sensor_mag
    timestamp: 232922682 (0.015603 seconds ago)
    timestamp_sample: 232921710 (972 us before timestamp)
    device_id: 396809 (Type: 0x06, I2C:1 (0x0E))
    x: 0.15000
    y: -0.35454
    z: -0.14772
    temperature: nan
    error_count: 0

Instance 1:
 sensor_mag
    timestamp: 232935544 (0.016545 seconds ago)
    timestamp_sample: 232934561 (983 us before timestamp)
    device_id: 396321 (Type: 0x06, I2C:4 (0x0C))
    x: -0.03712
    y: -0.36666
    z: -0.01666
    temperature: nan
    error_count: 0
```

**Command:** `listener vehicle_magnetometer`

```
TOPIC: vehicle_magnetometer
 vehicle_magnetometer
    timestamp: 124724354 (0.065822 seconds ago)
    timestamp_sample: 124723067 (1287 us before timestamp)
    device_id: 396809 (Type: 0x06, I2C:1 (0x0E))
    magnetometer_ga: [0.09386, 0.19637, -0.03759]
    calibration_count: 1
```

**Command:** `sensors status`

```
selected gyro: 2490378 (1)
validator: best: 0, prev best: 0, failsafe: NO (0 events)
sensor #0, prio: 50, state: OK
    val:   0.0051, lp:   0.0000 mean dev:  -0.0000 RMS:   0.0031 conf:   1.0000
    val:  -0.0016, lp:   0.0020 mean dev:   0.0000 RMS:   0.0049 conf:   1.0000
    val:   0.0022, lp:   0.0008 mean dev:   0.0000 RMS:   0.0207 conf:   1.0000
sensor #1, prio: 50, state: OK
    val:  -0.0012, lp:  -0.0018 mean dev:  -0.0000 RMS:   0.0007 conf:   1.0000
    val:  -0.0003, lp:  -0.0015 mean dev:  -0.0000 RMS:   0.0010 conf:   1.0000
    val:  -0.0003, lp:   0.0004 mean dev:  -0.0000 RMS:   0.0204 conf:   1.0000

selected accel: 2490378 (1)
validator: best: 0, prev best: 0, failsafe: NO (0 events)
sensor #0, prio: 50, state: OK
    val:  -0.1753, lp:  -0.1596 mean dev:  -0.0002 RMS:   0.0205 conf:   1.0000
    val:  -0.1645, lp:  -0.1791 mean dev:  -0.0006 RMS:   0.0262 conf:   1.0000
    val:  -9.7962, lp:  -9.8112 mean dev:  -0.0245 RMS:   0.2437 conf:   1.0000
sensor #1, prio: 50, state: OK
    val:  -0.0307, lp:  -0.0215 mean dev:  -0.0000 RMS:   0.0147 conf:   1.0000
    val:  -0.1831, lp:  -0.1915 mean dev:  -0.0003 RMS:   0.0233 conf:   1.0000
    val:  -9.8161, lp:  -9.8199 mean dev:  -0.0188 RMS:   0.2151 conf:   1.0000

[vehicle_magnetometer] selected MAG: 396809 (0)
validator: best: 0, prev best: 0, failsafe: NO (0 events)
sensor #0, prio: 75, state: OK
    val:   0.0938, lp:   0.0931 mean dev:   0.0062 RMS:   0.0271 conf:   1.0000
    val:   0.1949, lp:   0.1949 mean dev:   0.0017 RMS:   0.0174 conf:   1.0000
    val:  -0.0292, lp:  -0.0334 mean dev:  -0.0011 RMS:   0.0137 conf:   1.0000
sensor #1, prio: 50, state: OK
    val:  -0.2486, lp:  -0.2498 mean dev:  -0.0039 RMS:   0.0205 conf:   1.0000
    val:  -0.3903, lp:  -0.3912 mean dev:  -0.0015 RMS:   0.0077 conf:   1.0000
    val:   0.0693, lp:   0.0666 mean dev:  -0.0020 RMS:   0.0119 conf:   1.0000
MAG 396809 EN: 1, offset: [-0.004 -0.058 -0.005], scale: [1.000 1.000 1.000], Ext ROT: 0
MAG 396321 EN: 1, offset: [-0.345 1.726 -0.905], scale: [0.779 0.249 0.516], Internal

[vehicle_air_data] selected BARO: 4028193 (0)
validator: best: 0, prev best: 0, failsafe: NO (0 events)
sensor #0, prio: 50, state: OK
    val: 101305.0000, lp: 101310.2578 mean dev:  -0.1592 RMS:   2.6495 conf:   1.0000
    val:  34.8800, lp:  34.8769 mean dev:   0.0122 RMS:   0.0101 conf:   1.0000
    val:   1.6647, lp:   1.2353 mean dev:   0.0054 RMS:   0.2204 conf:   1.0000
BARO 4028193 EN: 1, offset: 0.000, Internal

Airspeed status:
    no data

[vehicle_acceleration] selected sensor: 2490378, rate: 809.1 Hz, estimated bias: [-0.0003 0.0003 -0.0158]
ACC 2490378 EN: 1, offset: [0.023 0.008 -0.004], scale: [1.000 1.000 1.000], Internal

[vehicle_angular_velocity] selected sensor: 2490378, rate: 8036.6 Hz FIFO, estimated bias: [-0.00188 -0.00152 0.00045]
GYRO 2490378 EN: 1, offset: [-0.007 -0.021 -0.001], Internal
vehicle_angular_velocity: gyro filter: 103106 events, 1321521us elapsed, 12.82us avg, min 9us max 177us 1.034us rms
vehicle_angular_velocity: gyro filter reset: 1 events
vehicle_angular_velocity: gyro selection changed: 1 events

[vehicle_gps_position] selected GPS: 0


[vehicle_imu] 0 - Accel: 6946826, interval: 1236.7 us (SD 0.7 us), Gyro: 6684682, interval: 1501.9 us (SD 30.0 us)
vehicle_imu: accel data gap: 0 events
vehicle_imu: gyro data gap: 0 events
ACC 6946826 EN: 1, offset: [0.066 -0.041 0.153], scale: [1.000 1.000 1.000], Internal
GYRO 6684682 EN: 1, offset: [-0.002 -0.001 -0.002], Internal

[vehicle_imu] 1 - Accel: 2490378, interval: 1244.3 us (SD 0.7 us), Gyro: 2490378, interval: 1244.3 us (SD 0.7 us)
vehicle_imu: accel data gap: 0 events
vehicle_imu: gyro data gap: 0 events
ACC 2490378 EN: 1, offset: [0.023 0.008 -0.004], scale: [1.000 1.000 1.000], Internal
GYRO 2490378 EN: 1, offset: [-0.007 -0.021 -0.001], Internal
```

With the GPS module, PX4 uses the magnetometer in the GPS module (`selected MAG: 396809`, priority 75). The magnetometer in the GPS module is not calibrated (offset about 0, scale 1.000).

### Which chip is which `device_id`

The type in the `device_id` gives the chip ([PX4 `drv_sensor.h`](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/drivers/drv_sensor.h)).

| `device_id` | Type | Chip | Note |
| --- | --- | --- | --- |
| 2490378 | 0x26 | ICM-42688-P (accel + gyro) | `vehicle_imu` 1. PX4 picks this IMU or the BMI088 itself |
| 6946826 | 0x6A | BMI088 accel | `vehicle_imu` 0 |
| 6684682 | 0x66 | BMI088 gyro | `vehicle_imu` 0 |
| 396809 | 0x06 | IST8310 in the GPS module | used by PX4 when the GPS module is connected |
| 396321 | 0x06 | IST8310 inside the Pixhawk | switched off (priority 0), not used by PX4 |
| 4028193 | 0x3D | MS5611 barometer | |
