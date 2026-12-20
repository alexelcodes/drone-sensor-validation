# Scripts

Run all scripts from the repository root folder, with the virtual environment active and QGroundControl closed (only one program can use the serial port). Setup: [sensor testing guide](../docs/sensor-testing-guide.md#setup).

| Script | What it does |
| --- | --- |
| [`experiment_app.py`](experiment_app.py) | **The test app** (Streamlit, runs in the browser). Connects to the Pixhawk over MAVLink, checks the firmware and saves the PX4 parameters, records all runs of an experiment, calculates the statistics, draws the graphs, proposes a verdict by the rules of the plan and writes the experiment report. Start: `streamlit run scripts/experiment_app.py` |
| [`sensor_capture.py`](sensor_capture.py) | Records the sensor messages (`HIGHRES_IMU`, `SCALED_PRESSURE`, `GPS_RAW_INT`) to CSV. Used by the app, can also run alone |
| [`check_data.py`](check_data.py) | Checks the CSV files of the experiments: number of samples, gaps between samples, empty values, repeated time stamps |
| [`gps_raw.py`](gps_raw.py) | Reads the raw GPS bytes from a PX4 log (`GPS_DUMP_COMM`) and decodes the u-blox (UBX) messages |
| [`check_connection.py`](check_connection.py) | Bring-up: waits for the MAVLink heartbeat and prints the protocol version |
| [`test_pymavlink.py`](test_pymavlink.py) | Bring-up: records 30 s of all MAVLink messages to CSV with a message rate summary |
| [`lidar_check.py`](lidar_check.py), [`lidar_view.py`](lidar_view.py) | Health check and live view of the RPLIDAR A1M8 (not used in the measurements) |
