"""Record Pixhawk sensor data to a CSV file.

Run from the terminal (venv active, QGroundControl closed):
    python sensor_capture.py --sensor imu --id test_gyro_YYYY-MM-DD_HHMM --minutes 0.5 --out ../experiments/test_gyro_YYYY-MM-DD_HHMM

--sensor: imu, baro or gps
The GUI (experiment_app.py) uses the same capture() function.
"""
import argparse
import collections
import csv
import os
import re
import socket
import struct
import threading
import time
from pymavlink import mavutil
from serial.tools import list_ports

PORT_LOCK = threading.Lock()  # only one program part may use the Pixhawk port at a time
WARMUP_S = 1.0  # skip the first second, the Pixhawk is still changing the message rate
SIM_PORT = "udpin:0.0.0.0:14550"  # PX4 SITL default GCS port


PIXHAWK_KEYS = ("px4", "pixhawk", "holybro", "usbmodem", "ttyacm")  # Pixhawk over USB
SIK_KEYS = ("ft231", "ftdi", "usbserial", "ttyusb", "usb serial", "usb uart")  # SiK radio: FTDI USB-UART chip


def looks_like(p, keys):
    text = f"{p.device} {p.description} {p.manufacturer}".lower()
    return any(k in text for k in keys)


def find_ports(radio=False):
    """Serial ports on this computer: {device: description}.
    The Pixhawk (USB) comes first, or the telemetry radio if radio=True (macOS, Linux and Windows)."""
    first = SIK_KEYS if radio else PIXHAWK_KEYS
    ports = sorted(list_ports.comports(), key=lambda p: not looks_like(p, first))
    found = {p.device: f"{p.device} ({p.description})" for p in ports}
    if simulator_running():  # SITL first, selected by default
        return {SIM_PORT: "Simulation (PX4 SITL, UDP 14550)", **found}
    return found


def detect_link():
    """"usb" if a Pixhawk is connected over USB, "radio" if only a telemetry radio is, otherwise None."""
    ports = list_ports.comports()
    if any(looks_like(p, PIXHAWK_KEYS) for p in ports):
        return "usb"
    if any(looks_like(p, SIK_KEYS) for p in ports):
        return "radio"
    return None


def simulator_running():
    """True if PX4 SITL is running (its UDP port 18570 is in use)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(("0.0.0.0", 18570))
        return False
    except OSError:
        return True
    finally:
        s.close()


# One function per sensor: MAVLink message -> one CSV row

def imu_row(m):
    # HIGHRES_IMU: IMU and magnetometer used by PX4, already in SI units
    return [m.time_usec,
            m.xacc, m.yacc, m.zacc,      # m/s^2
            m.xgyro, m.ygyro, m.zgyro,   # rad/s
            m.xmag, m.ymag, m.zmag]      # gauss


def baro_row(m):
    # SCALED_PRESSURE: barometer MS5611
    return [m.time_boot_ms * 1000,       # ms -> us
            m.press_abs,                 # hPa
            m.temperature / 100]         # 0.01 degC -> degC


def gps_row(m):
    # GPS_RAW_INT: M10 GPS
    return [m.time_usec, m.fix_type,
            m.lat, m.lon,                # degE7
            m.alt,                       # mm
            m.eph, m.epv,                # HDOP/VDOP * 100
            m.satellites_visible,
            m.h_acc, m.v_acc]            # mm


SENSORS = {
    "imu": {"msg": "HIGHRES_IMU", "msg_id": 105, "hz": 50, "row": imu_row,
            "header": ["time_usec", "xacc", "yacc", "zacc", "xgyro", "ygyro", "zgyro", "xmag", "ymag", "zmag"]},
    "baro": {"msg": "SCALED_PRESSURE", "msg_id": 29, "hz": 20, "row": baro_row,
             "header": ["time_usec", "pressure_hpa", "temperature_c"]},
    "gps": {"msg": "GPS_RAW_INT", "msg_id": 24, "hz": 10, "row": gps_row,
            "header": ["time_usec", "fix_type", "lat", "lon", "alt", "eph", "epv",
                       "satellites_visible", "h_acc", "v_acc"]},
}


def detect_gps_module(port, baud=115200, seconds=3):
    """True if the GPS module is connected, None if the port is busy right now.
    PX4 sends no GPS_RAW_INT if no GPS module was found since boot. If the module was
    unplugged later, PX4 still sends GPS_RAW_INT once per second, but with
    satellites_visible = 255 and eph = 65535 ("no GPS"). These do not count."""
    if not PORT_LOCK.acquire(blocking=False):
        return None  # port is busy (e.g. a recording is running), try again later
    conn = None
    try:
        conn = mavutil.mavlink_connection(port, baud=baud)
        if conn.wait_heartbeat(timeout=10) is None:
            raise RuntimeError("No heartbeat in 10 s: check USB, close other programs that use the port (e.g. QGC), or replug the Pixhawk.")
        end = time.time() + seconds
        while time.time() < end:
            m = conn.recv_match(type="GPS_RAW_INT", blocking=True, timeout=0.5)
            if m is not None and m.satellites_visible != 255 and m.eph != 65535:
                return True
        return False
    finally:
        if conn is not None:
            conn.close()
        PORT_LOCK.release()


PX4_VERSION = "1.17.0"  # the version the experiments are planned for
AUTOPILOTS = {12: "PX4", 3: "ArduPilot"}  # HEARTBEAT.autopilot (MAV_AUTOPILOT)


def firmware(port, baud=115200, timeout=10):
    """Return (autopilot, version), e.g. ("PX4", "1.17.0").
    The autopilot comes from HEARTBEAT, the version from AUTOPILOT_VERSION.flight_sw_version
    (major, minor and patch in the upper 3 bytes). Version is None if the board does not answer."""
    with PORT_LOCK:
        conn = mavutil.mavlink_connection(port, baud=baud)
        try:
            hb, end = None, time.time() + timeout
            while hb is None and time.time() < end:
                m = conn.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
                if m is not None and m.autopilot != mavutil.mavlink.MAV_AUTOPILOT_INVALID:  # skip ground stations
                    hb = m
            if hb is None:
                raise RuntimeError("No heartbeat in 10 s: check USB, close other programs that use the port (e.g. QGC), or replug the Pixhawk.")
            conn.target_system, conn.target_component = hb.get_srcSystem(), hb.get_srcComponent()
            name = AUTOPILOTS.get(hb.autopilot, f"unknown (autopilot {hb.autopilot})")
            version = None
            for _ in range(3):  # ask a few times, a message can get lost
                conn.mav.command_long_send(conn.target_system, conn.target_component,
                                           mavutil.mavlink.MAV_CMD_REQUEST_MESSAGE, 0,
                                           mavutil.mavlink.MAVLINK_MSG_ID_AUTOPILOT_VERSION, 0, 0, 0, 0, 0, 0)
                m = conn.recv_match(type="AUTOPILOT_VERSION", blocking=True, timeout=2)
                if m is not None:
                    v = m.flight_sw_version
                    version = f"{v >> 24 & 0xFF}.{v >> 16 & 0xFF}.{v >> 8 & 0xFF}"
                    break
        finally:
            conn.close()
    return name, version


def save_params(port, path, baud=115200, timeout=30):
    """Download all PX4 parameters from the Pixhawk and save them as 'NAME VALUE' lines.
    Returns the number of parameters saved."""
    with PORT_LOCK:
        conn = mavutil.mavlink_connection(port, baud=baud)
        try:
            if conn.wait_heartbeat(timeout=10) is None:
                raise RuntimeError("No heartbeat in 10 s: check USB, close other programs that use the port (e.g. QGC), or replug the Pixhawk.")
            conn.mav.param_request_list_send(conn.target_system, conn.target_component)
            params, total = {}, None
            end = time.time() + timeout
            while time.time() < end and (total is None or len(params) < total):
                m = conn.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
                if m is None:
                    continue
                total = m.param_count
                value = m.param_value
                if m.param_type != mavutil.mavlink.MAV_PARAM_TYPE_REAL32:
                    # PX4 sends integer parameters bit-for-bit inside the float field
                    value = struct.unpack("<i", struct.pack("<f", value))[0]
                params[m.param_id] = value
        finally:
            conn.close()
    with open(path, "w", encoding="utf-8") as f:
        for name in sorted(params):
            f.write(f"{name} {params[name]}\n")
    return len(params)


# device_id -> chip (see manual-sensor-check.md)
CHIPS = {2490378: "ICM-42688-P", 6946826: "BMI088", 6684682: "BMI088",
         396809: "IST8310 in the GPS module", 396321: "IST8310 inside the Pixhawk"}


def shell(conn, command, seconds=1.5):
    """Run one command in the PX4 console (like the QGC MAVLink Console) and return its text output."""
    data = list((command + "\n").encode())
    conn.mav.serial_control_send(mavutil.mavlink.SERIAL_CONTROL_DEV_SHELL,
                                 mavutil.mavlink.SERIAL_CONTROL_FLAG_EXCLUSIVE |
                                 mavutil.mavlink.SERIAL_CONTROL_FLAG_RESPOND,
                                 0, 0, len(data), data + [0] * (70 - len(data)))
    out, end = "", time.time() + seconds
    while time.time() < end:
        m = conn.recv_match(type="SERIAL_CONTROL", blocking=True, timeout=0.2)
        if m is not None and m.count:
            out += bytes(m.data[:m.count]).decode(errors="ignore")
    return out


def active_sensors(port, baud=115200):
    """device_id of the accel, gyro and magnetometer PX4 uses right now (None if not found)."""
    with PORT_LOCK:
        conn = mavutil.mavlink_connection(port, baud=baud)
        try:
            if conn.wait_heartbeat(timeout=10) is None:
                raise RuntimeError("No heartbeat in 10 s: check USB, close other programs that use the port (e.g. QGC), or replug the Pixhawk.")
            text = shell(conn, "listener sensor_selection") + shell(conn, "listener vehicle_magnetometer")
        finally:
            conn.close()
    found = {}
    for key, pattern in [("accel", r"accel_device_id: (\d+)"), ("gyro", r"gyro_device_id: (\d+)"),
                         ("mag", r"\bdevice_id: (\d+)")]:
        m = re.search(pattern, text.split("vehicle_magnetometer")[-1] if key == "mag" else text)
        found[key] = int(m.group(1)) if m else None
    return found


def request_rate(conn, s, hz):
    """Ask the Pixhawk to send the message of sensor s at hz. Returns the COMMAND_ACK (or None)."""
    conn.mav.command_long_send(conn.target_system, conn.target_component,
                               mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                               s["msg_id"], int(1e6 / hz), 0, 0, 0, 0, 0)
    return conn.recv_match(type="COMMAND_ACK", blocking=True, timeout=3)


class LiveReader:
    """Reads one sensor in the background for the live view. Nothing is saved.
    Keeps the port (PORT_LOCK) until stop() is called."""

    def __init__(self, sensor, port, baud=115200, seconds=30):
        self.s = SENSORS[sensor]
        self.header = self.s["header"]
        self.rows = collections.deque(maxlen=int(self.s["hz"] * seconds))  # last 30 s
        self.first = None  # first row, e.g. start pressure for the height change
        self.error = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(port, baud), daemon=True)
        self._thread.start()

    def _run(self, port, baud):
        with PORT_LOCK:
            conn = mavutil.mavlink_connection(port, baud=baud)
            try:
                if conn.wait_heartbeat(timeout=10) is None:
                    raise RuntimeError("No heartbeat in 10 s: check USB, close other programs that use the port (e.g. QGC), or replug the Pixhawk.")
                request_rate(conn, self.s, self.s["hz"])
                while not self._stop.is_set():
                    m = conn.recv_match(type=self.s["msg"], blocking=True, timeout=0.5)
                    if m is not None:
                        row = self.s["row"](m)
                        self.first = self.first or row
                        self.rows.append(row)
            except Exception as e:
                self.error = str(e)
            finally:
                conn.close()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=3)


def capture(sensor, minutes, csv_path, port, hz=None, progress=None, baud=115200):
    """Record one sensor to csv_path. progress(0..1) is called while recording.
    Returns a short summary (dict)."""
    s = SENSORS[sensor]
    hz = hz or s["hz"]
    os.makedirs(os.path.dirname(os.path.abspath(csv_path)), exist_ok=True)

    with PORT_LOCK:
        return _capture(s, hz, minutes, csv_path, port, baud, progress)


def _capture(s, hz, minutes, csv_path, port, baud, progress):
    conn = mavutil.mavlink_connection(port, baud=baud)  # baud matters only for the telemetry radio (57600)
    try:
        if conn.wait_heartbeat(timeout=10) is None:
            raise RuntimeError("No heartbeat in 10 s: check USB, close other programs that use the port (e.g. QGC), or replug the Pixhawk.")

        ack = request_rate(conn, s, hz)

        # warm-up: drop messages for 1 s
        end_warmup = time.time() + WARMUP_S
        while time.time() < end_warmup:
            conn.recv_match(blocking=True, timeout=0.1)

        count = 0
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["host_time"] + s["header"])  # host_time = computer clock, s
            start = time.time()
            while time.time() < start + minutes * 60:
                msg = conn.recv_match(type=s["msg"], blocking=True, timeout=1)
                if progress:
                    progress(min((time.time() - start) / (minutes * 60), 1.0))
                if msg is not None:
                    writer.writerow([time.time()] + s["row"](msg))
                    count += 1
            duration = time.time() - start
    finally:
        conn.close()

    return {"msg": s["msg"], "count": count, "duration": duration,
            "hz": count / duration, "requested_hz": hz,
            "ack": ack.result if ack else None, "csv_path": csv_path}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sensor", choices=SENSORS.keys(), required=True)
    ap.add_argument("--id", required=True, help="experiment ID, e.g. test_gyro_YYYY-MM-DD_HHMM")
    ap.add_argument("--minutes", type=float, required=True)
    ap.add_argument("--out", default=".", help="folder for the CSV file")
    ap.add_argument("--hz", type=float, help="message rate (default: imu 50, baro 20, gps 10)")
    ap.add_argument("--port", help="serial port (default: the Pixhawk, or the radio with --baud 57600)")
    ap.add_argument("--baud", type=int, default=115200, help="57600 for the SiK telemetry radio")
    args = ap.parse_args()

    port = args.port or next(iter(find_ports(radio=args.baud == 57600)), None)
    if port is None:
        raise SystemExit("No serial port found. Connect the Pixhawk or use --port.")
    print(f"Using port {port}")

    try:
        r = capture(args.sensor, args.minutes, os.path.join(args.out, f"{args.id}.csv"), port, args.hz, baud=args.baud)
    except (RuntimeError, KeyboardInterrupt) as e:
        raise SystemExit(f"Stopped: {e}")
    print(f"Requested {r['msg']} at {r['requested_hz']:g} Hz -> ack {r['ack']}")
    print(f"Saved {r['count']} messages in {r['duration']:.1f} s (~{r['hz']:.1f} Hz) to {r['csv_path']}")
