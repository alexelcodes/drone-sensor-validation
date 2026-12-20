# Sensor architecture

The drone has a Pixhawk 6C flight controller with PX4 1.17.0. It has these sensors:

| Sensor                    | Model       | Measures                            | Unit        | Connection          | Update rate                 |
| ------------------------- | ----------- | ----------------------------------- | ----------- | ------------------- | --------------------------- |
| Accelerometer + gyroscope | BMI088      | Acceleration and angular rate (X, Y, Z) | m/s², [rad/s](sensor-testing-guide.md#terms) | SPI, inside Pixhawk | accel ~808 Hz, gyro ~666 Hz |
| Accelerometer + gyroscope | ICM-42688-P | Acceleration and angular rate (X, Y, Z) | m/s², rad/s | SPI, inside Pixhawk | accel ~804 Hz, gyro ~804 Hz |
| Magnetometer              | IST8310     | Magnetic field (X, Y, Z)            | Gauss       | I2C, inside Pixhawk | ~46–47 Hz                   |
| Magnetometer              | IST8310     | Magnetic field (X, Y, Z)            | Gauss       | I2C, in GPS module  | ~46–47 Hz                   |
| Barometer                 | MS5611      | Air pressure and temperature        | Pa, °C      | I2C, inside Pixhawk | ~69 Hz                      |
| GPS                       | Holybro M10 | Position (lat, lon, alt)            | deg, m      | UART, GPS1 port     | ~10 Hz                      |
| Lidar                     | SLAMTEC RPLIDAR A1M8 | Distance around the sensor (360°) | m, deg | USB to the computer | not used in the tests |

The sensors were checked in the [QGC](sensor-testing-guide.md#terms) [MAVLink](sensor-testing-guide.md#terms) Console with `dmesg` and `listener` (see [manual sensor check](setup/manual-sensor-check.md)). To find out which magnetometer is in the GPS module, the GPS module was unplugged and the check was repeated.

Update rates were measured with `uorb top -1`, so they are approximate. These are rates inside PX4, not over MAVLink.

The lidar is part of the airframe but not part of the measurements. It was only checked on its own with [`lidar_check.py`](../scripts/lidar_check.py) (health `Good`) and [`lidar_view.py`](../scripts/lidar_view.py).

## Which sensor the data comes from

The Pixhawk has two IMUs and two magnetometers. PX4 uses one of each as the main sensor, and this is the data that is recorded.

| Measurement | Sensor | MAVLink message | Rate over USB |
| --- | --- | --- | --- |
| Acceleration, angular rate | ICM-42688-P or BMI088 | `HIGHRES_IMU` | 50 Hz (requested 50 Hz) |
| Magnetic field | IST8310 in the GPS module (main magnetometer) | `HIGHRES_IMU` | 50 Hz (same message as the [IMU](sensor-testing-guide.md#terms)); a new magnetometer value only about 13 times per second, because PX4 passes it on at most 15 times per second (`SENS_MAG_RATE` = 15 Hz) |
| Air pressure, temperature | MS5611 | `SCALED_PRESSURE` | 20 Hz (requested 20 Hz) |
| Position | M10 GPS | `GPS_RAW_INT` | 10 Hz (requested 10 Hz) |

Over USB the baud rate does not matter. Over the telemetry radio it is 57600 baud ([setup](setup/setup-and-recovery.md)).

Checked with `sensors status` and `listener vehicle_magnetometer` (output in the [manual sensor check](setup/manual-sensor-check.md#which-sensors-px4-uses), where the sensor IDs (`device_id`) are listed too):

- PX4 picks one of the two IMUs itself, and the choice can change after a restart. The app checks which one before each run and writes it in the report. The BMI088 is `vehicle_imu` 0, the ICM-42688-P is `vehicle_imu` 1.
- PX4 uses the magnetometer in the GPS module. The internal one is switched off (priority 0), so without the GPS module there is no magnetometer.
- The compass is calibrated in QGC (see [setup](setup/setup-and-recovery.md)).

Things to keep in mind:

- The `temperature` in `HIGHRES_IMU` is a fixed default (15 °C). The real temperature is in `SCALED_PRESSURE`.
- In a normal room the GPS has no fix (see [GPS fix types](sensor-testing-guide.md#gps-fix-types)). In the GPS repeater room it gets a 3D fix; the accuracy is measured in E5.

## Axes and time stamps

**Axes.** PX4 uses these axes ([FRD](sensor-testing-guide.md#terms)): X to the front, Y to the right, Z down ([PX4 docs](https://docs.px4.io/v1.17/en/contribute/notation)). The front is where the arrow on the Pixhawk points ([PX4 docs](https://docs.px4.io/v1.17/en/config/flight_controller_orientation)). The Pixhawk is not turned in the settings (`SENS_BOARD_ROT` = 0 in the [saved parameters](../baseline/pixhawk6c_px4_1.17.0.params)). So when the Pixhawk lies flat, gravity is on Z: Z ≈ −9.81 m/s² (E2).

The magnetometer is in the GPS module, not in the Pixhawk. It has the same axes only if the arrow on the GPS module points the same way as the arrow on the Pixhawk: PX4 does not turn it (`CAL_MAG0_ROT` = 0, the magnetometer in the GPS module). This matters for the heading in E3.

The GPS gives latitude and longitude in [WGS84](sensor-testing-guide.md#terms) ([MAVLink](https://mavlink.io/en/messages/common.html#GPS_RAW_INT)).

**Time.** Every CSV has two times:

- `time_usec`: the Pixhawk clock in µs. It starts counting when the Pixhawk is switched on ([source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/drivers/drv_hrt.h)). For the IMU it is the moment the value was measured ([source](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/mavlink/streams/HIGHRES_IMU.hpp)). The barometer message only has ms, the app turns it into µs.
- `host_time`: the computer clock in s, when the app got the message.

The graphs use the Pixhawk time. The duration and the rate in the report use the computer time. In the simulation they are a bit different, because the simulator is slower than real time.

## What PX4 does with the data (EKF)

PX4 uses a navigation filter called [EKF2](sensor-testing-guide.md#terms) (Extended Kalman Filter). It combines all sensors (IMU, magnetometer, barometer, GPS) to estimate the attitude, velocity and position of the drone. It also estimates the **bias** (a small constant error) of the gyroscope, the accelerometer and the magnetometer ([PX4 docs: EKF2](https://docs.px4.io/v1.17/en/advanced_config/tuning_the_ecl_ekf)).

Before PX4 sends `HIGHRES_IMU`, it subtracts these biases ([HIGHRES_IMU.hpp](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/mavlink/streams/HIGHRES_IMU.hpp)):

```
gyro  = gyro  − gyro_bias
accel = accel − accel_bias
mag   = mag   − mag_bias
```

So the recorded IMU and magnetometer data is the sensor data after the EKF correction, not the raw sensor. The barometer (`SCALED_PRESSURE`) and GPS (`GPS_RAW_INT`) data come straight from the sensor, the EKF does not change them ([SCALED_PRESSURE.hpp](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/mavlink/streams/SCALED_PRESSURE.hpp), [GPS_RAW_INT.hpp](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/mavlink/streams/GPS_RAW_INT.hpp)).

The biases that are subtracted right now can be seen in the MAVLink Console with `listener estimator_sensor_bias`.

**Can it be switched off?**

- Gyroscope and accelerometer: parameter `EKF2_IMU_CTRL` (bit 0 = gyro bias, bit 1 = accel bias, default 7 = all on, [module.yaml](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/ekf2/module.yaml)). If a bit is off, the EKF does not estimate that bias and `HIGHRES_IMU` is sent without it ([EKF2.cpp](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/ekf2/EKF2.cpp), `PublishSensorBias`). This also changes how PX4 corrects the attitude.
- Magnetometer: `EKF2_MAG_TYPE` = None (5) means that the EKF does not use the magnetometer at all ([params_magnetometer.yaml](https://github.com/PX4/PX4-Autopilot/blob/v1.17.0/src/modules/ekf2/params_magnetometer.yaml)). The magnetometer itself still works and is still sent in `HIGHRES_IMU`, but the EKF learns no magnetometer bias, so nothing is subtracted. The normal setting is Automatic (0).

### Check on the drone

Checked with `listener estimator_sensor_bias` before and after a test:

- **E1, E2:** during a 5 min run on the table, the gyro and accel bias changed much less than the noise (gyro: about 0.0001 rad/s, noise 0.0006 rad/s). So the correction is almost constant and does not change the noise. E1 and E2 use the normal settings.
- **E3:** with `EKF2_MAG_TYPE` = Automatic and a magnet near the GPS module, the EKF took about 0.05 [gauss](sensor-testing-guide.md#terms) of the magnet's field as "bias" within a minute and removed it from the data, even on the ground. With None, the bias stayed 0. Without a magnet, both settings give the same values. So **E3 uses `EKF2_MAG_TYPE` = None**, and it is set back to Automatic after the test.

The heading from PX4 (`ATTITUDE`) is also an EKF result. The EKF mixes the magnetometer with the gyroscope and does not use magnetometer data that does not fit (innovation consistency test, `EKF2_MAG_GATE`, [PX4 docs: EKF2](https://docs.px4.io/v1.17/en/advanced_config/tuning_the_ecl_ekf)). So it does not show the full effect of a disturbance, and E3 calculates the heading from `xmag` and `ymag`.

## Block diagram

```mermaid
flowchart LR
    subgraph PX["Pixhawk 6C"]
        A["BMI088<br>accel + gyro"] -->|SPI| FC["PX4"]
        B["ICM-42688-P<br>accel + gyro"] -->|SPI| FC
        C["IST8310<br>magnetometer (off)"] -->|I2C| FC
        D["MS5611<br>barometer"] -->|I2C| FC
    end
    subgraph GM["GPS module"]
        E["M10 GPS"]
        F["IST8310<br>magnetometer"]
    end
    E -->|UART| FC
    F -->|I2C| FC
    FC -->|USB, MAVLink| PC["Computer"]
    PC --> CSV["CSV file"]
```
