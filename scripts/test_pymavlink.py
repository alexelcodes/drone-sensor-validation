import csv
import time
import os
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
DURATION_SEC = 30
OUTPUT_PATH = "baseline/telemetry_capture.csv"
SUMMARY_PATH = "baseline/capture_summary.txt"

conn = mavutil.mavlink_connection(PORT, baud=BAUD)
conn.wait_heartbeat()
print(f"Heartbeat OK: system {conn.target_system}, component {conn.target_component}")

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["timestamp", "msg_type", "field", "value"])

    start = time.time()
    counts = {}

    while time.time() - start < DURATION_SEC:
        msg = conn.recv_match(blocking=True, timeout=2)
        if msg is None:
            continue
        msg_type = msg.get_type()
        if msg_type == "BAD_DATA":
            continue

        counts[msg_type] = counts.get(msg_type, 0) + 1
        ts = time.time()

        for field in msg.get_fieldnames():
            writer.writerow([ts, msg_type, field, getattr(msg, field)])

summary_lines = [f"Done. {DURATION_SEC}s capture saved to {OUTPUT_PATH}",
                  "Message counts (update rate = count / duration):"]
for msg_type, count in counts.items():
    summary_lines.append(f"  {msg_type}: {count} msgs, ~{count/DURATION_SEC:.1f} Hz")

summary_text = "\n".join(summary_lines)
print(summary_text)

with open(SUMMARY_PATH, "w", encoding="utf-8") as f:
    f.write(summary_text + "\n")
