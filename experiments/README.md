# Experiments

Every folder is one experiment, created by the [test app](../scripts/experiment_app.py). The folder name is the experiment ID: `test_<sensor>_YYYY-MM-DD_HHMM`.

## Main experiments (E1–E5)

These are the experiments defined in the [measurement plan](../docs/measurement-plan.md). Their pass criteria were fixed before the data was recorded.

| | Experiment | Date | Conditions | Result | Verdict |
| --- | --- | --- | --- | --- | --- |
| E1 | [Gyroscope noise](test_gyro_2026-11-10_1413/test_gyro_2026-11-10_1413.md) | 2026-11-10 | indoors, still on a table, USB, 3 × 5 min | std 0.00051–0.00061 rad/s (limit 0.00073) | as expected |
| E2 | [Accelerometer noise](test_accel_2026-11-20_1040/test_accel_2026-11-20_1040.md) | 2026-11-20 | indoors, still on a table, USB, 3 × 5 min | std 0.0060–0.0095 m/s² (limit X/Y 0.0096, Z 0.0103), \|a\| 9.806 m/s² | as expected |
| E3 | [Magnetic interference](test_mag_2026-11-06_1741/test_mag_2026-11-06_1741.md) | 2026-11-06 | indoors, magnet at 40 → 20 → 10 → 5 cm, 6 steps × 30 s | heading wrong (> 5°) from 20 cm, \|B\| over the PX4 limit (0.2 gauss) only at 5 cm, full recovery | as expected, with the "interesting deviation" from the plan |
| E4 | [Barometer stability](test_baro_2026-11-20_1245/test_baro_2026-11-20_1245.md) | 2026-11-20 | indoors, away from doors and fans, USB, 3 × 5 min | std 0.028–0.033 hPa ≈ 0.24–0.28 m (limit 0.041 hPa); slow drift up to 0.7 m | as expected |
| E5 | [GPS position stability](test_gps_2026-11-10_1717/test_gps_2026-11-10_1717.md) | 2026-11-10 | GPS repeater room, USB, 3 × 10 min | CEP 1.71–1.98 m (limit 3.0 m), 3D fix 100 %; jumps up to 7.5 m while `h_acc` < 0.7 m | as expected |

## Extra GPS runs (observations, not part of the plan)

| Experiment | Date | Conditions | Result |
| --- | --- | --- | --- |
| [Outdoors, next to a building](test_gps_2026-11-27_1222/test_gps_2026-11-27_1222.md) | 2026-11-27 | open sky next to a building, telemetry radio, 1 × 10 min | CEP 7.8 m, max 31 m, `h_acc` at most 1.9 m |
| [Outdoors, open area (1)](test_gps_2026-12-03_1145/test_gps_2026-12-03_1145.md) | 2026-12-03 | open area, telemetry radio, 2 × 10 min | CEP about 1 m, `h_acc` < 0.5 m |
| [Outdoors, open area (2)](test_gps_2026-12-03_1216/test_gps_2026-12-03_1216.md) | 2026-12-03 | open area, telemetry radio, 3 × 3 min | CEP about 1 m, `h_acc` < 0.5 m (max distance 3.8 m over both open-area tests) |
| [Raw GPS data](test_gps_raw_2026-12-04_1324/test_gps_raw_2026-12-04_1324.md) | 2026-12-04 | indoors, onboard log with `GPS_DUMP_COMM` | raw u-blox (UBX) messages decoded from the PX4 log with [`gps_raw.py`](../scripts/gps_raw.py): module firmware, message rates, noise and jamming indicators |

The analysis of all experiments is in the [sensor report](../docs/sensor-report.md#7-graphs-and-calculated-results).

## What is in an experiment folder

```
test_gyro_2026-11-10_1413/
├── test_gyro_2026-11-10_1413.md        report: setup, results, graphs, verdict and notes
├── params.txt                          all PX4 parameters, read before the first run
├── test_gyro_..._summary.png           graphs of the whole experiment
├── test_gyro_..._hist.png
└── run1/ run2/ run3/
    ├── test_gyro_..._run1.csv          raw data of the run
    └── test_gyro_..._run1.png          graph of the run
```

CSV columns and units: [sensor testing guide → Data (CSV columns)](../docs/sensor-testing-guide.md#data-csv-columns).
