from pymavlink import mavutil
import sys
from serial.tools import list_ports


def find_pixhawk_port():
    """First serial port that looks like a Pixhawk (macOS, Linux or Windows)."""
    for p in list_ports.comports():
        text = f"{p.device} {p.description} {p.manufacturer}".lower()
        if any(k in text for k in ("px4", "pixhawk", "holybro", "usbmodem", "ttyacm")):
            return p.device
    return None


# Port: given on the command line (e.g. "python scripts/check_connection.py COM3"), otherwise found automatically
PORT = sys.argv[1] if len(sys.argv) > 1 else find_pixhawk_port()
if PORT is None:
    raise SystemExit("Pixhawk port not found. Give it on the command line, e.g. COM3 or /dev/ttyACM0.")
BAUD = 57600

print(f"Connecting to {PORT}...")
conn = mavutil.mavlink_connection(PORT, baud=BAUD)
hb = conn.wait_heartbeat(timeout=10)
if hb is None:
    raise SystemExit("No heartbeat in 10 s: check USB, close QGC, or replug the Pixhawk.")
print(f"Heartbeat received! system={conn.target_system}, component={conn.target_component}")
print(f"Wire protocol version: {conn.WIRE_PROTOCOL_VERSION}")
