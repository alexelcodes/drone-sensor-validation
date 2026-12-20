"""Live top-down view of RPLIDAR A1M8 scans.

Usage (with the venv active):
    python lidar_view.py           (port found automatically)
    python lidar_view.py COM4      (or give the port)
Close the window or press Ctrl+C to stop.
"""
import numpy as np
import matplotlib.pyplot as plt
from rplidar import RPLidar
import sys
from serial.tools import list_ports


def find_lidar_port():
    """First serial port that looks like a USB-UART adapter (macOS, Linux or Windows)."""
    for p in list_ports.comports():
        text = f"{p.device} {p.description} {p.manufacturer}".lower()
        if any(k in text for k in ("usbserial", "cp210", "silicon labs", "ch340", "ftdi", "ttyusb", "uart")):
            return p.device
    return None


# Port: given on the command line (e.g. "python lidar_check.py COM4"), otherwise found automatically
PORT = sys.argv[1] if len(sys.argv) > 1 else find_lidar_port()
if PORT is None:
    raise SystemExit("Lidar port not found. Give it on the command line, e.g. COM4 or /dev/ttyUSB0.")
BAUD = 115200
MAX_DIST_M = 6.0  # lidar range is 0.15-6 m

lidar = RPLidar(PORT, baudrate=BAUD)

plt.ion()
fig = plt.figure()
ax = fig.add_subplot(projection="polar")
ax.set_rmax(MAX_DIST_M)
ax.set_theta_zero_location("N")  # 0 deg at the top
ax.set_theta_direction(-1)       # angles go clockwise, like the lidar
points = ax.scatter([], [], s=4)
ax.set_title("RPLIDAR A1M8 - live scan (distance in m)")

try:
    for scan in lidar.iter_scans():
        # each point is (quality, angle_deg, distance_mm)
        angles = np.radians([p[1] for p in scan])
        dists = [p[2] / 1000 for p in scan]  # mm -> m
        points.set_offsets(np.c_[angles, dists])
        plt.pause(0.01)
        if not plt.fignum_exists(fig.number):
            break
except KeyboardInterrupt:
    pass
finally:
    lidar.stop()
    lidar.stop_motor()
    lidar.disconnect()
