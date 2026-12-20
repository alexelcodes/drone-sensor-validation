"""Read the raw GPS data from a PX4 log (.ulg) and decode it.

Before the test, in QGroundControl set GPS_DUMP_COMM = 1 (Full communication),
GPS_SAT_INFO = 1 and SDLOG_MODE = 2 (from boot until shutdown), then reboot the Pixhawk.
PX4 then saves every byte that the GPS module sends into the log (topic gps_dump).

Run from the terminal (venv active, in scripts):
    python gps_raw.py ../experiments/test_gps_raw_YYYY-MM-DD_HHMM/log.ulg

Steps:
1. Read the gps_dump messages from the log.
2. Keep only the bytes that came from the GPS (not the ones PX4 sent to it).
3. Join the bytes in time order into one stream.
4. Split the stream into UBX messages (start bytes 0xB5 0x62, checksum check).
5. Decode the messages: NAV-PVT (position), NAV-DOP, NAV-STATUS, MON-RF
   (noise, jamming, antenna) and NAV-SAT (every satellite and its signal).

Output in the same folder as the log:
    gps_messages.csv all bytes from the GPS, split into UBX messages, one message per row (hex)
    gps_raw.csv      one row per position update (NAV-PVT + NAV-DOP + NAV-STATUS)
    gps_rf.csv       one row per MON-RF message (about 1 per second)
    gps_sat.csv      one row per satellite in every NAV-SAT message (only with GPS_SAT_INFO = 1)
    gps_raw.txt      summary: which messages the GPS sent and how many
"""
import argparse
import collections
import csv
import os
import struct
from pyulog import ULog

SYNC = b"\xb5\x62"  # every UBX message starts with these two bytes
NAMES = {(0x01, 0x07): "NAV-PVT", (0x01, 0x35): "NAV-SAT", (0x01, 0x03): "NAV-STATUS",
         (0x01, 0x04): "NAV-DOP", (0x01, 0x12): "NAV-VELNED", (0x01, 0x22): "NAV-CLOCK",
         (0x02, 0x15): "RXM-RAWX", (0x05, 0x01): "ACK-ACK", (0x05, 0x00): "ACK-NAK",
         (0x01, 0x20): "NAV-TIMEGPS", (0x0A, 0x04): "MON-VER", (0x0A, 0x09): "MON-HW",
         (0x0A, 0x0B): "MON-HW2", (0x0A, 0x38): "MON-RF", (0x06, 0x8A): "CFG-VALSET"}
ANTENNA = {0: "init", 1: "unknown", 2: "ok", 3: "short", 4: "open"}
JAMMING = {0: "unknown", 1: "ok", 2: "warning", 3: "critical"}
SYSTEM = {0: "GPS", 1: "SBAS", 2: "Galileo", 3: "BeiDou", 5: "QZSS", 6: "GLONASS"}
FIX = {0: "no fix", 1: "dead reckoning", 2: "2D", 3: "3D", 4: "GNSS + dead reckoning", 5: "time only"}


def read_stream(path):
    """Steps 1-3: all bytes the GPS sent, in time order."""
    dump = ULog(path, ["gps_dump"]).data_list
    if not dump:
        raise SystemExit("No gps_dump in this log. Was GPS_DUMP_COMM = 1 before the recording?")
    d = dump[0].data
    stream = bytearray()
    for i in range(len(d["timestamp"])):
        n = int(d["len"][i])
        if n & 0x80:  # top bit set = message from PX4 to the GPS, skip it
            continue
        stream += bytes(int(d[f"data[{k}]"][i]) for k in range(n))
    return bytes(stream)


def checksum(data):
    """UBX checksum (8-bit Fletcher) over class, id, length and payload."""
    a = b = 0
    for x in data:
        a = (a + x) & 0xFF
        b = (b + a) & 0xFF
    return bytes([a, b])


def split_ubx(stream):
    """Step 4: yield (class, id, payload) for every UBX message with a correct checksum."""
    i = 0
    while True:
        i = stream.find(SYNC, i)
        if i < 0 or i + 6 > len(stream):
            return
        cls, mid, length = stream[i + 2], stream[i + 3], struct.unpack_from("<H", stream, i + 4)[0]
        end = i + 6 + length + 2
        if end > len(stream):
            return
        if checksum(stream[i + 2:end - 2]) == stream[end - 2:end]:
            yield cls, mid, stream[i + 6:end - 2], stream[i:end]
            i = end
        else:
            i += 1  # not a real message start, look further


def nav_pvt(p):
    """Step 5: the fields of NAV-PVT that the report uses (u-blox protocol description)."""
    itow, = struct.unpack_from("<I", p, 0)
    fix, flags, _, num_sv = struct.unpack_from("<BBBB", p, 20)
    lon, lat, height, hmsl, h_acc, v_acc = struct.unpack_from("<iiiiII", p, 24)
    return {"itow_ms": itow, "fix": FIX.get(fix, fix), "satellites": num_sv,
            "lat": lat * 1e-7, "lon": lon * 1e-7, "alt_m": hmsl / 1000,
            "h_acc_m": h_acc / 1000, "v_acc_m": v_acc / 1000}


def nav_dop(p):
    """NAV-DOP: dilution of precision, scale 0.01 (smaller = better satellite geometry)."""
    itow, g, pd, t, v, h, n, e = struct.unpack_from("<I7H", p, 0)
    return itow, {"gdop": g / 100, "pdop": pd / 100, "hdop": h / 100, "vdop": v / 100}


def nav_status(p):
    """NAV-STATUS: time to first fix and time since the GPS started."""
    itow, = struct.unpack_from("<I", p, 0)
    ttff, msss = struct.unpack_from("<II", p, 8)
    return itow, {"ttff_s": ttff / 1000, "since_start_s": msss / 1000}


def mon_rf(p):
    """MON-RF: one block (24 bytes) per RF band of the receiver."""
    rows = []
    for b in range(p[1]):
        k = 4 + 24 * b
        noise, agc = struct.unpack_from("<HH", p, k + 12)
        rows.append({"block": p[k], "jamming": JAMMING[p[k + 1] & 0x03],
                     "antenna": ANTENNA.get(p[k + 2], p[k + 2]), "noise": noise,
                     "agc_percent": round(agc / 8191 * 100, 1), "jam_indicator": p[k + 16]})
    return rows


def nav_sat(p):
    """NAV-SAT: one block (12 bytes) per satellite the GPS sees."""
    itow, = struct.unpack_from("<I", p, 0)
    rows = []
    for n in range(p[5]):
        k = 8 + 12 * n
        gnss, sv, cno, elev, azim = struct.unpack_from("<BBBbh", p, k)
        flags, = struct.unpack_from("<I", p, k + 8)
        rows.append({"itow_ms": itow, "system": SYSTEM.get(gnss, gnss), "satellite": sv,
                     "signal_dbhz": cno, "elevation_deg": elev, "azimuth_deg": azim,
                     "used": (flags >> 3) & 1})
    return rows


def write_csv(path, rows):
    if rows:
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log", help="PX4 log file (.ulg)")
    folder = os.path.dirname(os.path.abspath(ap.parse_args().log))
    stream = read_stream(ap.parse_args().log)

    count = collections.Counter()
    rows = []
    rf_rows = []
    msg_rows = []
    sat_rows = []
    extra = collections.defaultdict(dict)  # iTOW -> DOP and status fields of the same update
    version = []
    for cls, mid, payload, raw in split_ubx(stream):
        name = NAMES.get((cls, mid), f"0x{cls:02X} 0x{mid:02X}")
        count[name] += 1
        msg_rows.append({"nr": len(msg_rows) + 1, "message": name, "class": f"0x{cls:02X}",
                         "id": f"0x{mid:02X}", "payload_bytes": len(payload), "raw_hex": raw.hex(" ").upper()})
        if (cls, mid) == (0x01, 0x07) and len(payload) >= 92:
            rows.append(nav_pvt(payload))
        if (cls, mid) == (0x01, 0x04) and len(payload) >= 18:
            itow, fields = nav_dop(payload)
            extra[itow].update(fields)
        if (cls, mid) == (0x01, 0x03) and len(payload) >= 16:
            itow, fields = nav_status(payload)
            extra[itow].update(fields)
        if (cls, mid) == (0x0A, 0x38):
            rf_rows += mon_rf(payload)
        if (cls, mid) == (0x01, 0x35):
            sat_rows += nav_sat(payload)
        if (cls, mid) == (0x0A, 0x04):  # MON-VER: text blocks of 30 and 10 bytes
            parts = [payload[:30], payload[30:40]] + [payload[k:k + 30] for k in range(40, len(payload), 30)]
            version = [p.split(b"\0")[0].decode(errors="replace") for p in parts]

    empty = {"gdop": "", "pdop": "", "hdop": "", "vdop": "", "ttff_s": "", "since_start_s": ""}
    rows = [{**r, **empty, **extra.get(r["itow_ms"], {})} for r in rows]
    write_csv(os.path.join(folder, "gps_messages.csv"), msg_rows)
    write_csv(os.path.join(folder, "gps_raw.csv"), rows)
    write_csv(os.path.join(folder, "gps_rf.csv"), rf_rows)
    write_csv(os.path.join(folder, "gps_sat.csv"), sat_rows)

    lines = [f"Bytes from the GPS: {len(stream)}", ""]
    if version:
        lines += ["GPS module (MON-VER):"] + [f"  {v}" for v in version if v] + [""]
    lines += ["UBX messages:"]
    lines += [f"  {name:12s} {n}" for name, n in count.most_common()]
    if rows:
        last = rows[-1]
        lines += ["", f"NAV-PVT rows: {len(rows)}",
                  f"Last: {last['fix']}, {last['satellites']} satellites, h_acc {last['h_acc_m']:.2f} m"]
    if rf_rows:
        r = rf_rows[-1]
        lines += [f"Last MON-RF: antenna {r['antenna']}, jamming {r['jamming']}, noise {r['noise']}"]
    if sat_rows:
        last = [r for r in sat_rows if r["itow_ms"] == sat_rows[-1]["itow_ms"]]
        lines += [f"Last NAV-SAT: {len(last)} satellites seen, {sum(r['used'] for r in last)} used"]
    else:
        lines += ["No NAV-SAT (set GPS_SAT_INFO = 1 to get the satellite list)"]
    text = "\n".join(lines)
    with open(os.path.join(folder, "gps_raw.txt"), "w") as f:
        f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
