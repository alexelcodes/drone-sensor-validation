"""Quick check that the RPLIDAR A1M8 is connected and sends scans.

Usage (with the venv active):
    python lidar_check.py          (port found automatically)
    python lidar_check.py COM4     (or give the port)
"""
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

lidar = RPLidar(PORT, baudrate=BAUD)
try:
    print("Info:", lidar.get_info())
    print("Health:", lidar.get_health())

    for i, scan in enumerate(lidar.iter_scans()):
        # each point is (quality, angle_deg, distance_mm)
        print(f"scan {i}: {len(scan)} points, first point: {scan[0]}")
        if i >= 4:
            break
finally:
    lidar.stop()
    lidar.stop_motor()
    lidar.disconnect()
