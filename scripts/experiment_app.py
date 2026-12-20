"""App for recording a sensor experiment.

Start from the repository root folder (venv active, QGroundControl closed):
    streamlit run scripts/experiment_app.py

Each experiment creates experiments/<ID>/ with:
    <ID>.md      experiment report (filled in by the app)
    params.txt   PX4 parameters read from the Pixhawk before the first run
    runN/        data (.csv) and graph (.png) of each run
"""
import re
import shutil
import sys
import textwrap
import time
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
import matplotlib.colors as mcolors  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from sensor_capture import (CHIPS, SENSORS, SIM_PORT, LiveReader, active_sensors, capture,  # noqa: E402
                            PX4_VERSION, detect_gps_module, find_ports, firmware, detect_link, save_params)

EXPERIMENTS_DIR = Path(__file__).parent.parent / "experiments"
WIRING_DIAGRAM = "../../docs/setup/wiring-diagram.svg"  # relative to experiments/<ID>/

# ---------- Lists for the form (edit here) ----------

LOCATIONS = ["Indoor", "GPS repeater room", "Outdoor"]
CONNECTIONS = {"USB cable": 115200, "Telemetry radio (SiK, 57600 baud)": 57600}
# expected result per experiment, copied from docs/measurement-plan.md
EXPECTED = {
    "E1 Gyroscope noise": "Std not more than 1.5 × the datasheet value, so the limit is ICM-42688-P: "
                          "0.00073 rad/s, BMI088: 0.0037 rad/s. The mean should be close to 0, because PX4 removes "
                          "the bias.",
    "E2 Accelerometer noise": "Std not more than 1.5 × the datasheet value, so the limit is ICM-42688-P: "
                              "X/Y 0.00956, Z 0.0103 m/s²; BMI088: 0.0338 m/s². |a| = 9.807 ± 0.05 m/s² "
                              "(PX4 calibrates to standard gravity).",
    "E3 Magnetic interference": "At 40 cm the heading changes less than 5° and |B| less than 0.2 gauss. The closer "
                                "the magnet, the bigger the heading change. After the magnet is removed, both are back "
                                "within these limits.",
    "E4 Barometer stability": "Std of the pressure not more than 1.5 × the datasheet value: 0.041 hPa "
                              "(about 0.34 m of height).",
    "E5 GPS position stability": "3D fix the whole time. CEP not more than 1.5 × the datasheet value: 3.0 m.",
}
# units of columns that differ from the experiment unit
UNITS = {"height_change_m": "m", "temperature_c": "°C", "heading_deg": "°", "satellites_visible": "", "fix_type": "",
         "east_m": "m", "north_m": "m", "h_acc_m": "m"}
EARTH_R = 6371000  # m, mean Earth radius
M_PER_HPA = 8.3  # near the ground 1 hPa is about 8 m (8.3 m at sea level)
# experiments with fixed steps (one run per step), from docs/measurement-plan.md
STEPS = {"mag": ["baseline", "40 cm", "20 cm", "10 cm", "5 cm", "baseline"]}
# runs and minutes per run from docs/measurement-plan.md (point 8); E3: minutes per step
GRAPH_DPI = 200  # sharp enough to zoom in on GitHub
MIN_MINUTES = 0.5  # shortest run; 0 in the Duration field is replaced by this
PLAN_DEFAULTS = {"gyro": (3, 5.0), "accel": (3, 5.0), "mag": (6, 0.5), "baro": (3, 5.0), "gps": (3, 10.0)}
# E1: gyroscope noise from the datasheets (°/s/√Hz) and the limits, see docs/measurement-plan.md
GYRO_NOISE = {"ICM-42688-P": 0.0028, "BMI088": 0.014}
E1_LIMIT_FACTOR = 1.5  # std limit = 1.5 × datasheet
# E2: accelerometer noise from the datasheets (µg/√Hz for X, Y, Z) and the limits, see docs/measurement-plan.md
ACCEL_NOISE = {"ICM-42688-P": (65, 65, 70), "BMI088": (230, 230, 230)}
G0 = 9.80665  # m/s², PX4 calibrates the accelerometer to this value (CONSTANTS_ONE_G)
E2_LIMIT_FACTOR = 1.5  # std limit = 1.5 × datasheet
E2_GRAVITY_LIMIT = 0.05  # m/s², allowed |mean |a| − G0|
# E4: barometer noise from the datasheet (MS5611, OSR 1024 as set by PX4) and the limit, see docs/measurement-plan.md
BARO_NOISE = 0.027  # hPa
E4_LIMIT_FACTOR = 1.5  # noise limit = 1.5 × datasheet
E4_MIN_RANGE = 0.05  # hPa (about 0.4 m), smallest ± range of the pressure-over-time graph
# E5: GPS accuracy from the datasheet (Holybro M10, CEP) and the limit, see docs/measurement-plan.md
GPS_CEP = 2.0  # m
E5_LIMIT_FACTOR = 1.5  # CEP limit = 1.5 × datasheet
# E3: limits for the change from the first baseline, see docs/measurement-plan.md
E3_HEADING_LIMIT = 5.0  # °, chosen in the plan
E3_FIELD_LIMIT = 0.2  # gauss, EKF2_MAG_CHK_STR (PX4 treats the magnetometer as bad above this)
VERDICTS = ["not decided yet", "As expected", "Deviation", "Inconclusive"]  # verdict words used in all reports

# experiment name -> sensor, short name for the ID, what is measured, unit, CSV columns
EXPERIMENTS = {
    "E1 Gyroscope noise": ("imu", "gyro", "Angular rate", "rad/s", ["xgyro", "ygyro", "zgyro"]),
    "E2 Accelerometer noise": ("imu", "accel", "Acceleration", "m/s²", ["xacc", "yacc", "zacc"]),
    "E3 Magnetic interference": ("imu", "mag", "Magnetic field", "gauss", ["mag_norm", "heading_deg"]),
    "E4 Barometer stability": ("baro", "baro", "Air pressure", "hPa", ["pressure_hpa", "height_change_m", "temperature_c"]),
    "E5 GPS position stability": ("gps", "gps", "Position", "m",
                                  ["east_m", "north_m", "h_acc_m", "satellites_visible", "fix_type"]),
}


def stat_columns(f):
    """Columns for the results table. For the accelerometer also |a| (acc_norm). E3 only |B|. E4 without the
    height change (it is only the pressure × 8.3 m/hPa, the noise in metres is in the check table)."""
    if f["short"] == "mag":  # E3: only |B| (the heading change is in the step table)
        return ["mag_norm"]
    if f["short"] == "gps":  # E5: only the position; satellites and fix type are in the check table
        return ["east_m", "north_m"]
    extra = {"accel": ["acc_norm"]}
    return [c for c in f["columns"] if c != "height_change_m"] + extra.get(f["short"], [])


def in_runs(over, runs):
    """' in runs 1, 3' for the runs over the limit; '' if the experiment has only one run."""
    if len(runs) == 1:
        return ""
    return f" in run{'s' if len(over) > 1 else ''} {', '.join(str(r['run']) for r in over)}"


def all_runs(runs):
    """' in all runs', or '' if the experiment has only one run."""
    return " in all runs" if len(runs) > 1 else ""


def max_word(runs):
    """'max ' before the worst value, only if there is more than one run."""
    return "max " if len(runs) > 1 else ""


def step_name(f, k):
    """' (40 cm)' for experiments with steps, otherwise ''."""
    steps = STEPS.get(f["short"])
    return f" ({steps[k - 1]})" if steps else ""


def mean_heading(df):
    """Average heading in degrees (0..360), works across 359° -> 0°."""
    h = np.radians(df["heading_deg"])
    return np.degrees(np.arctan2(np.sin(h).mean(), np.cos(h).mean())) % 360


def heading_steps(f, runs):
    """E3 table rows: step, mean |B|, |B| change and heading change from the first baseline, and if they are
    over the limits from the plan."""
    base_h, base_b = mean_heading(runs[0]["df"]), runs[0]["df"]["mag_norm"].mean()
    rows = []
    for x in runs:
        b = x["df"]["mag_norm"].mean()
        dh = (mean_heading(x["df"]) - base_h + 180) % 360 - 180
        rows.append({"step": STEPS[f["short"]][x["k"] - 1], "mean_B": b, "dB": b - base_b, "dH": dh,
                     "heading_big": bool(abs(dh) > E3_HEADING_LIMIT),
                     "field_big": bool(abs(b - base_b) > E3_FIELD_LIMIT)})
    return rows


def gps_metres(df, ref=None):
    """E5: position in metres from the mean position (or from ref = (lat, lon)).
    Samples without a 3D fix (fix_type < 3) get no position."""
    fix = df["fix_type"] >= 3
    lat, lon = df["lat"].where(fix) / 1e7, df["lon"].where(fix) / 1e7
    lat0, lon0 = ref if ref else (lat.mean(), lon.mean())
    df["north_m"] = np.radians(lat - lat0) * EARTH_R
    df["east_m"] = np.radians(lon - lon0) * EARTH_R * np.cos(np.radians(lat0))
    df["h_acc_m"] = df["h_acc"].where(fix) / 1000  # mm -> m; without a fix PX4 sends 4294967295 (unknown)
    return df


def gps_cep(df):
    """E5: CEP = median distance (m) of the 3D-fix positions from the mean position. NaN without a fix."""
    return float(np.sqrt(df["east_m"] ** 2 + df["north_m"] ** 2).median())


def e5_checks(runs):
    """E5: check each run against the limit from the plan."""
    rows = []
    for x in runs:
        d = x["df"]
        fix = d["fix_type"] >= 3
        cep = gps_cep(d)
        cep_ok = None if np.isnan(cep) else bool(cep <= E5_LIMIT_FACTOR * GPS_CEP)
        rows.append({"run": x["k"], "cep": cep, "cep_ok": cep_ok, "ratio": cep / GPS_CEP,
                     "fix_ok": bool(fix.all()), "no_fix": int((~fix).sum()), "any_fix": bool(fix.any()),
                     "max_dist": float(np.sqrt(d["east_m"] ** 2 + d["north_m"] ** 2).max()),
                     "px4_pct": 100 * float((fix & (d["satellites_visible"] >= GPS_REQ_NSATS)
                                             & (d["h_acc_m"] <= GPS_REQ_EPH)).mean()),
                     "sats": float(d["satellites_visible"].where(fix).mean()),
                     "sats_min": float(d["satellites_visible"].where(fix).min()),
                     "hacc_med": float(d["h_acc_m"].median()), "hacc_max": float(d["h_acc_m"].max())})
    return rows


def e5_verdict(runs):
    """E5: verdict by the rule in the plan, with the reason. The user can change it in the app."""
    rows = e5_checks(runs)
    if not any(r["any_fix"] for r in rows):
        return "Inconclusive", "there was no 3D fix at all, so there is no position (go outdoors and repeat)."
    bad = []
    lost = [r for r in rows if not r["fix_ok"]]
    if lost:
        bad.append("no 3D fix during part of run" + ("s " if len(lost) > 1 else " ")
                   + ", ".join(f"{r['run']} ({r['no_fix']} samples)" for r in lost))
    over = [r for r in rows if r["cep_ok"] is False]
    if over:
        worst = max(r["cep"] for r in over)
        bad.append(f"the CEP is above the limit{in_runs(over, runs)} ({max_word(runs)}{worst:.2f} m = "
                   f"{worst / (E5_LIMIT_FACTOR * GPS_CEP):.2f} × limit)")
    if not bad:
        return "As expected", f"3D fix the whole time and the CEP is below the limit{all_runs(runs)}."
    return "Deviation", "; ".join(bad) + "."


def make_gps_summary_graph(f, runs, path):
    """E5: CEP per run with the datasheet value and the limit."""
    rows = e5_checks(runs)
    fig, a1 = plt.subplots(figsize=(7, 4.2))
    ceps = [0 if np.isnan(r["cep"]) else r["cep"] for r in rows]
    bars = a1.bar([f"run {r['run']}" for r in rows], ceps, 0.5,
                  color=[shade(RUN_COLORS[i % len(RUN_COLORS)]) for i in range(len(rows))])  # as the CEP circles
    a1.axhline(GPS_CEP, color="black", linestyle="--", linewidth=1, label="datasheet (Holybro M10)", zorder=0.5)
    a1.axhline(E5_LIMIT_FACTOR * GPS_CEP, color="red", linewidth=1.2, label=f"limit {E5_LIMIT_FACTOR:g}×",
               zorder=0.5)  # behind the bars, so no line crosses a number
    top = 1.4 * max(ceps + [E5_LIMIT_FACTOR * GPS_CEP])
    a1.set_ylim(0, top)
    for bar, r in zip(bars, rows):  # the number inside the bar (white), so no line crosses it; a low bar: above it
        h = bar.get_height()
        x = bar.get_x() + bar.get_width() / 2
        text = "no fix" if np.isnan(r["cep"]) else f"{r['cep']:.2f}"
        if h > 0.12 * top:
            a1.text(x, h - 0.02 * top, text, ha="center", va="top", fontsize=8, color="white", fontweight="bold")
        else:
            a1.text(x, h + 0.02 * top, text, ha="center", va="bottom", fontsize=8)
    a1.set_ylabel("CEP: half of the positions are closer (m)")
    a1.set_title("Spread: below the red line = OK", fontsize=10)
    a1.legend(fontsize=7, loc="upper left")
    a1.grid(axis="y", alpha=0.3)
    a1.set_axisbelow(True)  # the grid behind the bars too
    sensor_title(fig, f"{f['name']} — {f['id']}: all runs", f, runs)
    fig.text(0.01, 0.01, textwrap.fill(f"Condition: {f['condition']}", 110), fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def make_gps_all_graph(f, runs, path):
    """E5: one panel per run, all at the same scale. In each: the positions around the run's own mean position,
    the measured CEP, the datasheet CEP and the limit."""
    colors = RUN_COLORS
    n = len(runs)
    fig, axes = plt.subplots(1, n, figsize=(max(4.2 * n, 6), 4.8), squeeze=False)  # one run: wide enough for the title
    axes = axes[0]
    reach = E5_LIMIT_FACTOR * GPS_CEP * 1.15  # the limit circle always fits
    for x in runs:
        d = x["df"]
        if not np.isnan(gps_cep(d)):
            reach = max(reach, float(np.nanmax(np.abs(d[["east_m", "north_m"]].to_numpy()))) * 1.05)
    for ax, x, color in zip(axes, runs, colors * 2):
        d = x["df"]
        cep = gps_cep(d)
        if np.isnan(cep):  # no 3D fix in this run
            ax.text(0.5, 0.5, "No 3D fix: no position", transform=ax.transAxes, ha="center", va="center")
            ax.set_title(f"run {x['k']}: no 3D fix", fontsize=9)
        else:
            ax.scatter(d["east_m"], d["north_m"], s=2, color=shade(color, light=True), label="position")
            ax.add_patch(plt.Circle((0, 0), cep, fill=False, color=shade(color), linewidth=2, label="measured CEP"))
            ax.add_patch(plt.Circle((0, 0), GPS_CEP, fill=False, color="black", linewidth=1, linestyle="--",
                                    label=f"datasheet {GPS_CEP:g} m"))
            ax.add_patch(plt.Circle((0, 0), E5_LIMIT_FACTOR * GPS_CEP, fill=False, color="red", linewidth=1.2,
                                    label=f"limit {E5_LIMIT_FACTOR * GPS_CEP:g} m"))
            ax.set_title(f"run {x['k']}: CEP {cep:.2f} m", fontsize=9)
        ax.set_xlim(-reach, reach)
        ax.set_ylim(-reach, reach)
        ax.set_aspect("equal")
        ax.set_xlabel("East (m)")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("North (m)")
    handles = [Line2D([], [], marker="o", linestyle="", color=shade(colors[0], light=True), markersize=4,
                      label="position (light colour)")]
    handles += [h for ax in axes for h in ax.patches][:3]
    sensor_title(fig, f"Position — {f['id']}: all runs (same scale)", f, runs, fontsize=10)
    cond = textwrap.fill(f"Condition: {f['condition']}", int(16 * fig.get_figwidth()))  # fits the graph width
    fig.text(0.01, 0.01, cond, fontsize=8)
    below = (0.45 + 0.15 * cond.count("\n")) / fig.get_figheight()  # room for the condition text
    if len(handles) > 1:  # legend under the panels, so it covers no data
        handles[1].set_label("measured CEP (same colour, dark)")
        fig.legend(handles=handles, fontsize=7, loc="lower center", ncol=4, bbox_to_anchor=(0.5, below))
        below += 0.5 / fig.get_figheight()
    fig.tight_layout(rect=(0, below, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def gyro_expected(active):
    """E1: (chip, expected std, limit) in rad/s for the IMU that PX4 used, None if unknown.
    Each HIGHRES_IMU value is the average over 5 ms, so std ≈ datasheet value × √100 Hz."""
    chip = next((c for c in GYRO_NOISE if active and c in active), None)
    if chip is None:
        return None
    expected = np.radians(GYRO_NOISE[chip]) * 10
    return chip, expected, E1_LIMIT_FACTOR * expected


def e1_checks(runs):
    """E1: check each run against the limit from the plan."""
    rows = []
    for x in runs:
        g = gyro_expected(x.get("active"))
        std = [x["df"][c].std() for c in ("xgyro", "ygyro", "zgyro")]
        rows.append({"run": x["k"], "chip": g[0] if g else "unknown", "std": std, "max_std": max(std),
                     "ratio": [s / g[1] for s in std] if g else None,
                     "limit": g[2] if g else None, "std_ok": bool(max(std) <= g[2]) if g else None})
    return rows


def e1_verdict(runs):
    """E1: verdict by the rule in the plan, with the reason. The user can change it in the app."""
    rows = e1_checks(runs)
    if not rows or any(r["limit"] is None for r in rows):
        return VERDICTS[0], "the IMU was not found, so the limit is not known (repeat the run)."
    limit = rows[0]["limit"]
    bad = []
    for i, axis in enumerate("XYZ"):
        over = [r for r in rows if r["std"][i] > limit]
        if over:
            worst = max(r["std"][i] for r in over)
            bad.append(f"{axis} is above the limit{in_runs(over, runs)} ({max_word(runs)}{gyro_num(worst)} rad/s = "
                       f"{worst / limit:.2f} × limit)")
    if not bad:
        return "As expected", f"all axes are below the limit{all_runs(runs)}."
    return "Deviation", "; ".join(bad) + "."


def accel_expected(active):
    """E2: (chip, expected std [X, Y, Z], limits [X, Y, Z]) in m/s², None if unknown. std ≈ datasheet × g × √100 Hz."""
    chip = next((c for c in ACCEL_NOISE if active and c in active), None)
    if chip is None:
        return None
    expected = [n * 1e-6 * G0 * 10 for n in ACCEL_NOISE[chip]]
    return chip, expected, [E2_LIMIT_FACTOR * e for e in expected]


def e2_checks(runs):
    """E2: check each run against the limits from the plan."""
    rows = []
    for x in runs:
        d, g = x["df"], accel_expected(x.get("active"))
        std = [d[c].std() for c in ("xacc", "yacc", "zacc")]
        norm = d["acc_norm"].mean()
        rows.append({"run": x["k"], "chip": g[0] if g else "unknown", "std": std, "limits": g[2] if g else None,
                     "ratio": [s / e for s, e in zip(std, g[1])] if g else None,
                     "std_ok": bool(all(s <= lim for s, lim in zip(std, g[2]))) if g else None,
                     "norm": norm, "gravity": norm - G0, "gravity_ok": bool(abs(norm - G0) <= E2_GRAVITY_LIMIT)})
    return rows


def e2_verdict(runs):
    """E2: verdict by the rule in the plan, with the reason. The user can change it in the app."""
    rows = e2_checks(runs)
    if not rows or any(r["limits"] is None for r in rows):
        return VERDICTS[0], "the IMU was not found, so the limit is not known (repeat the run)."
    bad = []
    for i, axis in enumerate("XYZ"):
        over = [r for r in rows if r["std"][i] > r["limits"][i]]
        if over:
            worst = max(over, key=lambda r: r["std"][i] / r["limits"][i])
            bad.append(f"{axis} is above the limit{in_runs(over, runs)} "
                       f"({max_word(runs)}{fixed_num(worst['std'][i], 'accel')} m/s² = "
                       f"{worst['std'][i] / worst['limits'][i]:.2f} × limit)")
    far = [r for r in rows if not r["gravity_ok"]]
    if far:
        worst = max(far, key=lambda r: abs(r["gravity"]))
        bad.append(f"the mean |a| is more than {E2_GRAVITY_LIMIT:g} m/s² away from {G0:.3f} in "
                   f"run{'s' if len(far) > 1 else ''} {', '.join(str(r['run']) for r in far)} "
                   f"(max {worst['gravity']:+.5f} m/s²)")
    if not bad:
        return "As expected", f"all axes are below the limit and the mean |a| is within {G0:.3f} ± {E2_GRAVITY_LIMIT:g} m/s²{all_runs(runs)}."
    return "Deviation", "; ".join(bad) + "."


def e3_verdict(f, runs):
    """E3: verdict by the rule in the plan, with the reason. The user can change it in the app."""
    n = len(STEPS[f["short"]])
    if len(runs) < n:
        return VERDICTS[0], f"only {len(runs)} of {n} steps are done."
    rows = heading_steps(f, runs)
    bad = []
    at40 = rows[1]
    if at40["heading_big"] or at40["field_big"]:
        bad.append(f"at {at40['step']} the change is already over a limit (heading {at40['dH']:+.1f}°, "
                   f"|B| {at40['dB']:+.4f} gauss)")
    for prev, cur in zip(rows[1:-2], rows[2:-1]):  # 40 → 20 → 10 → 5 cm
        if abs(cur["dH"]) <= abs(prev["dH"]):
            bad.append(f"the heading change does not grow from {prev['step']} to {cur['step']}")
            break
    last = rows[-1]
    if last["heading_big"] or last["field_big"]:
        bad.append(f"at the second baseline the values are not back (heading {last['dH']:+.1f}°, "
                   f"|B| {last['dB']:+.4f} gauss)")
    if not bad:
        return "As expected", ("at 40 cm both changes are within the limits, the heading change grows as the magnet "
                               "comes closer, and at the second baseline both are back.")
    return "Deviation", "; ".join(bad) + "."


def e4_checks(runs):
    """E4: check each run against the limit from the plan."""
    rows = []
    for x in runs:
        std = float(x["df"]["pressure_hpa"].std())
        rows.append({"run": x["k"], "std": std, "ratio": std / BARO_NOISE,
                     "std_ok": bool(std <= E4_LIMIT_FACTOR * BARO_NOISE)})
    return rows


def e4_verdict(runs):
    """E4: verdict by the rule in the plan, with the reason. A jump (door opened) = Inconclusive is set by the user."""
    rows = e4_checks(runs)
    limit = E4_LIMIT_FACTOR * BARO_NOISE
    over = [r for r in rows if not r["std_ok"]]
    if not over:
        return "As expected", f"the std of the pressure is below the limit{all_runs(runs)}."
    worst = max(r["std"] for r in over)
    return "Deviation", (f"the std is above the limit{in_runs(over, runs)} ({max_word(runs)}{fixed_num(worst, 'baro')} hPa = "
                         f"{worst / limit:.2f} × limit).")


def make_baro_summary_graph(f, runs, path):
    """E4: std per run with the datasheet value and the limit, and the pressure over time for all runs."""
    rows = e4_checks(runs)
    names = [f"run {r['run']}" for r in rows]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
    bars = a1.bar(names, [r["std"] for r in rows], 0.5)
    a1.bar_label(bars, labels=[fixed_num(r["std"], "baro") for r in rows], fontsize=8, padding=3)
    a1.axhline(BARO_NOISE, color="black", linestyle="--", linewidth=1, label="datasheet (MS5611, OSR 1024)")
    a1.axhline(E4_LIMIT_FACTOR * BARO_NOISE, color="red", linewidth=1.2, label=f"limit {E4_LIMIT_FACTOR:g}×")
    a1.set_ylim(0, 1.4 * max([r["std"] for r in rows] + [E4_LIMIT_FACTOR * BARO_NOISE]))
    a1.set_ylabel("std of the pressure (hPa)")
    a1.set_title("Noise: below the red line = OK", fontsize=10)
    a1.legend(fontsize=7, loc="upper left")
    for x in runs:
        d = x["df"]
        t = (d["time_usec"] - d["time_usec"].iloc[0]) / 1e6
        avg = d["pressure_hpa"].rolling(int(10 * f["hz"]), center=True).mean()
        a2.plot(t, avg - d["pressure_hpa"].iloc[: int(10 * f["hz"])].mean(), linewidth=1.3, label=f"run {x['k']}")
    a2.axhline(0, color="black", linewidth=0.6)
    lo, hi = a2.get_ylim()
    a2.set_ylim(min(lo, -E4_MIN_RANGE), max(hi, E4_MIN_RANGE))  # at least ±0.05 hPa: tiny changes stay small
    a2.set_xlabel("Time since start (s)")
    a2.set_ylabel("pressure change from the start (hPa)")
    a2.secondary_yaxis("right", functions=(lambda p: -M_PER_HPA * p, lambda h: -h / M_PER_HPA)).set_ylabel(
        "height change (m)")
    a2.set_title("Pressure over time (10 s average): slow changes and jumps", fontsize=10)
    a2.legend(fontsize=7, loc="upper left")
    a1.grid(axis="y", alpha=0.3)
    a2.grid(alpha=0.3)
    sensor_title(fig, f"{f['name']} — {f['id']}: all runs", f, runs)
    fig.text(0.01, 0.01, f"Condition: {f['condition']}", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def make_accel_summary_graph(f, runs, path):
    """E2: std per axis for all runs with the datasheet value and the limits."""
    cols, x = ("xacc", "yacc", "zacc"), np.arange(3)
    w = 0.8 / len(runs)
    fig, a1 = plt.subplots(figsize=(7, 4.2))
    for i, r in enumerate(runs):
        a1.bar(x - 0.4 + w * (i + 0.5), [r["df"][c].std() for c in cols], w, label=f"run {r['k']}")
    chips = {g[0]: g for g in (accel_expected(r.get("active")) for r in runs) if g}
    for chip, expected, limits in chips.values():
        for i in range(3):
            a1.hlines(expected[i], i - 0.45, i + 0.45, colors="black", linestyles="--", linewidth=1,
                      label=f"expected std ({chip}, datasheet × 10)" if i == 0 else None)
            a1.hlines(limits[i], i - 0.45, i + 0.45, colors="red", linewidth=1.2,
                      label=f"limit {E2_LIMIT_FACTOR:g}× ({chip})" if i == 0 else None)
    top = max([r["df"][c].std() for r in runs for c in cols] + [v for g in chips.values() for v in g[2]])
    a1.set_ylim(0, 1.4 * top)  # room for the legend
    a1.set_xticks(x, ["X", "Y", "Z"])
    a1.set_ylabel("std (m/s²)")
    a1.set_title("Noise: below the red line = OK", fontsize=10)
    a1.legend(fontsize=7, loc="upper left", ncol=2)
    a1.grid(axis="y", alpha=0.3)
    sensor_title(fig, f"{f['name']} — {f['id']}: all runs", f, runs)
    fig.text(0.01, 0.01, f"Condition: {f['condition']}", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def make_summary_graph(f, runs, path):
    """E1: std per axis for all runs, with the datasheet value and the limit."""
    x = np.arange(3)
    w = 0.8 / len(runs)
    fig, a1 = plt.subplots(figsize=(7, 4.2))
    for i, r in enumerate(runs):
        a1.bar(x - 0.4 + w * (i + 0.5), [r["df"][c].std() for c in ("xgyro", "ygyro", "zgyro")], w,
               label=f"run {r['k']}")
    for chip in dict.fromkeys(gyro_expected(r.get("active")) for r in runs):
        if chip:
            a1.axhline(chip[1], color="black", linestyle="--", linewidth=1, label=f"expected std ({chip[0]}, datasheet × 10)")
            a1.axhline(chip[2], color="red", linewidth=1.2, label=f"limit {E1_LIMIT_FACTOR:g}× ({chip[0]})")
    a1.set_xticks(x, ["X", "Y", "Z"])
    a1.set_ylabel("std (rad/s)")
    a1.set_title("Noise: below the red line = OK", fontsize=10)
    a1.legend(fontsize=7, loc="upper left", ncol=2)
    a1.grid(axis="y", alpha=0.3)
    lo, hi = a1.get_ylim()
    a1.set_ylim(0, 1.3 * hi)  # room for the legend
    sensor_title(fig, f"{f['name']} — {f['id']}: all runs", f, runs)
    fig.text(0.01, 0.01, textwrap.fill(f"Condition: {f['condition']}", 110), fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def make_steps_graph(f, rows, path):
    """E3: heading change and |B| change for each step, with the limits from the plan."""
    labels = [r["step"] for r in rows]
    x = range(len(rows))
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    a1.plot(x, [r["dH"] for r in rows], marker="o")
    a1.axhspan(-E3_HEADING_LIMIT, E3_HEADING_LIMIT, color="green", alpha=0.12, label=f"±{E3_HEADING_LIMIT:g}° (limit)")
    a1.set_ylabel("Heading change (°)")
    a1.set_title("Heading: inside the green band = small change", fontsize=10)
    a2.plot(x, [r["dB"] for r in rows], marker="o", color="#ff7f0e")
    a2.axhspan(-E3_FIELD_LIMIT, E3_FIELD_LIMIT, color="green", alpha=0.12,
               label=f"±{E3_FIELD_LIMIT:g} gauss (PX4 limit)")
    a2.set_ylabel("|B| change (gauss)")
    a2.set_title("Field strength: outside the green band = PX4 would treat the magnetometer as bad", fontsize=10)
    a2.set_xticks(list(x), labels)
    a2.set_xlabel("Step (distance of the magnet from the GPS module)")
    for a in (a1, a2):
        a.axhline(0, color="black", linewidth=0.6)
        a.legend(fontsize=7, loc="upper left")
        a.grid(alpha=0.3)
    sensor_title(fig, f"{f['name']} — {f['id']}", f)
    fig.text(0.01, 0.01, textwrap.fill(f"Condition: {f['condition']}", 110), fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def make_timeline_graph(f, runs, path):
    """E3: |B| and the heading change over the whole test, all steps one after another."""
    base_h = mean_heading(runs[0]["df"])
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.5), sharex=True)
    t0 = 0.0
    for x in runs:
        d = x["df"]
        t = t0 + (d["time_usec"] - d["time_usec"].iloc[0]) / 1e6
        dh = (d["heading_deg"] - base_h + 180) % 360 - 180
        a1.plot(t, dh, linewidth=0.6, color="#0071e3")
        a2.plot(t, d["mag_norm"], linewidth=0.6, color="#ff7f0e")
        for a in (a1, a2):
            a.axvline(t0, color="grey", linewidth=0.6)
        a1.text(t0 + (t.iloc[-1] - t0) / 2, 1.02, STEPS[f["short"]][x["k"] - 1], transform=a1.get_xaxis_transform(),
                ha="center", fontsize=8)
        t0 = t.iloc[-1] + 2  # small gap between the steps (the magnet was moved there)
    a1.axhspan(-E3_HEADING_LIMIT, E3_HEADING_LIMIT, color="green", alpha=0.12, label=f"±{E3_HEADING_LIMIT:g}° (limit)")
    a1.set_ylabel("Heading change (°)")
    a1.legend(fontsize=7, loc="lower left")
    base_b = runs[0]["df"]["mag_norm"].mean()
    a2.axhspan(base_b - E3_FIELD_LIMIT, base_b + E3_FIELD_LIMIT, color="green", alpha=0.12,
               label=f"baseline ±{E3_FIELD_LIMIT:g} gauss (PX4 limit)")
    a2.set_ylabel("|B| (gauss)")
    a2.set_xlabel("Time (s), steps one after another")
    a2.legend(fontsize=7, loc="lower left")
    for a in (a1, a2):
        a.grid(alpha=0.3)
    sensor_title(fig, f"{f['name']} — {f['id']}: whole test", f, runs)
    fig.text(0.01, 0.01, textwrap.fill(f"Condition: {f['condition']}", 110), fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def active_sensor(short, port, baud):
    """Chip PX4 uses right now for this experiment. None for the barometer and GPS (only one chip)."""
    if short not in ("gyro", "accel", "mag"):
        return None
    try:
        dev = active_sensors(port, baud)[short]
    except Exception:
        return "unknown (could not ask PX4)"
    if dev is None:
        return "none"
    return f"{CHIPS.get(dev, 'unknown chip')} ({dev})"


def sensor_name(short, gps_connected):
    if short in ("gyro", "accel"):
        return "not checked"
    if short == "mag":
        return "IST8310 in the GPS module" if gps_connected else "none (no GPS module)"
    return {"baro": "MS5611", "gps": "Holybro M10 GPS"}[short]


# ---------- Report and graph ----------

def mean_num(c, v):
    """Mean with 4 decimals where 3 digits hide the result (E2: 9.81 does not show 9.807 vs 9.82)."""
    if c in ("east_m", "north_m") and abs(v) < 1e-6:  # E5: 0 by definition (from the mean position)
        return "0"
    return f"{v:.4f}" if c in ("zacc", "acc_norm") else num(v)


FIXED_DECIMALS = {"gyro": 6, "accel": 5, "mag": 4, "baro": 4}  # same number of decimals in all tables


def fixed_num(v, short):
    """All values of one experiment with the same number of decimals, so the columns are easy to compare."""
    t = f"{v:.{FIXED_DECIMALS[short]}f}"
    return t[1:] if t.startswith("-") and float(t) == 0 else t


# E5: PX4 uses the GPS only above these values (saved parameters, baseline/pixhawk6c_px4_1.17.0.params)
RUN_COLORS = ("tab:blue", "tab:orange", "tab:green", "tab:purple", "tab:brown", "tab:pink")  # E5: one colour per run


def shade(color, light=False):
    """E5: one colour per run, light for the positions and dark for their CEP circle."""
    r, g, b = mcolors.to_rgb(color)
    k = 0.55 if light else -0.35  # mix with white (light) or with black (dark)
    return (r + (1 - r) * k, g + (1 - g) * k, b + (1 - b) * k) if light else (r * (1 + k), g * (1 + k), b * (1 + k))


GPS_REQ_NSATS = 6  # EKF2_REQ_NSATS
GPS_REQ_EPH = 3.0  # m, EKF2_REQ_EPH
GPS_DECIMALS = {"east_m": 2, "north_m": 2, "h_acc_m": 2, "satellites_visible": 1, "fix_type": 1}


def gps_num(v, c):
    """E5: metres with 2 decimals, satellites and fix type with 1 decimal."""
    if np.isnan(v):
        return "no data"
    t = f"{v:.{GPS_DECIMALS.get(c, 2)}f}"
    return t[1:] if t.startswith("-") and float(t) == 0 else t


def gyro_num(v):
    """E1: 6 decimals."""
    return fixed_num(v, "gyro")


def num(v):
    """Readable number: 3 significant digits, no 1e-05 style. Big numbers (pressure) with 3 decimals."""
    if np.isnan(v):  # e.g. GPS position without a fix
        return "no data"
    if abs(v) < 1e-9:  # e.g. the mean of height_change_m
        return "0"
    if abs(v) >= 100:
        return f"{v:.3f}"
    return np.format_float_positional(v, precision=3, unique=False, fractional=False, trim="-")


def make_graph(df, f, path):
    """One small graph per column, with the mean as a dashed line."""
    t = (df["time_usec"] - df["time_usec"].iloc[0]) / 1e6
    cols = [c for c in f["columns"] if c != "height_change_m"]  # E4: height is a second axis of the pressure graph
    fig, axes = plt.subplots(len(cols), 1, figsize=(9, 1.0 + 2.0 * len(cols)), sharex=True,
                             sharey=f["short"] == "gyro", squeeze=False)  # same scale only for the gyro
    imu = f["short"] in ("gyro", "accel")  # noise experiments: also a 1 s average and the ± std band
    for ax, c in zip(axes[:, 0], cols):
        y = df[c]
        if c == "heading_deg":  # E3: change from the mean heading of this step (no jump between 359° and 0°)
            m = mean_heading(df)
            y = (df[c] - m + 180) % 360 - 180
        mean, std = y.mean(), y.std()
        ax.plot(t, y, linewidth=0.5 if imu else 0.7, color="#9aa7b4" if imu else None,
                label="raw" if imu else None)
        if imu:
            ax.plot(t, df[c].rolling(int(f["hz"]), center=True).mean(), linewidth=1.3, color="#0071e3",
                    label="1 s average")
            ax.axhspan(mean - std, mean + std, color="#0071e3", alpha=0.15, zorder=3, label="± std (noise)")
        if c not in ("satellites_visible", "fix_type", "h_acc_m"):  # E5: no mean line for these
            ax.axhline(mean, color="black", linestyle="--", linewidth=0.8, label="mean" if imu else None)
        if f["short"] == "baro" and c == "pressure_hpa":
            ax.plot(t, df[c].rolling(int(10 * f["hz"]), center=True).mean(), color="black", linewidth=1.2,
                    label="10 s average")
            ax.legend(fontsize=7, loc="upper right")
            ax.secondary_yaxis("right", functions=(lambda p, m=mean: -M_PER_HPA * (p - m),
                                                   lambda h, m=mean: m - h / M_PER_HPA)).set_ylabel("height change (m)")
        ax.ticklabel_format(axis="y", useOffset=False)  # show 1012.8, not 0.8 + 1.012e3
        unit = UNITS.get(c, f["unit"])
        ax.set_ylabel(f"{c} ({unit})" if unit else c)
        if c == "temperature_c":
            ax.set_title(f"{c}: mean {mean:.2f}, std {std:.2f} {unit}", fontsize=9, loc="left")
        elif c in ("satellites_visible", "fix_type"):  # E5: a count and a code, mean and std mean little
            ax.set_title(f"{c}: min {y.min():.0f}, max {y.max():.0f}", fontsize=9, loc="left")
            ax.set_ylim(y.min() - 1, y.max() + 1)  # room around the line, also when it is flat
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))  # only whole numbers
        elif c == "h_acc_m":  # E5: the GPS's own estimate of its position error
            ax.set_title(f"{c}: median {gps_num(y.median(), c)}, max {gps_num(y.max(), c)} {unit} "
                         f"(the GPS's own error estimate)", fontsize=9, loc="left")
            ax.set_ylim(bottom=0)
        elif f["short"] == "gps" and np.isnan(mean):  # no 3D fix: no position
            ax.set_title(f"{c}: no data (no 3D fix)", fontsize=9, loc="left")
        elif f["short"] == "gps":  # E5: no mean, it is 0 by definition (the position is from the mean position)
            ax.set_title(f"{c}: std {gps_num(std, c)} {unit}", fontsize=9, loc="left")
        elif f["short"] in FIXED_DECIMALS:  # E1, E2, E4: same number format as in the report tables
            ax.set_title(f"{c}: mean {fixed_num(mean, f['short'])}, std {fixed_num(std, f['short'])} {unit}",
                         fontsize=9, loc="left")
        else:
            ax.set_title(f"{c}: mean {mean_num(c, mean)}, std {num(std)} {unit}", fontsize=9, loc="left")
        if c == "heading_deg":
            ax.set_ylabel("heading − mean (°)")
            ax.set_title(f"heading: mean {m:.1f}°, std {std:.2f}° (shown as the change from the mean)",
                         fontsize=9, loc="left")
        ax.grid(alpha=0.3)
    axes[-1, 0].set_xlabel("Time since start (s)")
    if imu:
        axes[0, 0].legend(fontsize=7, ncol=4, loc="upper right")
    sensor_title(fig, f"{f['name']} — {f['id']}", f)
    fig.text(0.01, 0.01, f"Condition: {f['condition']}", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def make_histogram(df, f, path):
    """All axes in one histogram (value − mean), each with its own bell curve (dashed, same colour):
    if the bars follow the bell curve, the noise is random."""
    cols = f["columns"]
    if f.get("short") in ("gyro", "accel"):  # E1, E2: one panel per axis, so the curves do not lie on top of each other
        return make_histogram_panels(df, f, path)
    fig, ax = plt.subplots(figsize=(8, 4))
    for c in cols:
        _, _, patches = ax.hist(df[c] - df[c].mean(), bins=int(np.clip(np.sqrt(len(df)), 20, 80)), histtype="step",
                                density=True, linewidth=1.2, label=f"{c} (std {num(df[c].std())})")
        s = df[c].std()
        xx = np.linspace(-4 * s, 4 * s, 300)
        ax.plot(xx, np.exp(-xx ** 2 / (2 * s * s)) / (s * np.sqrt(2 * np.pi)), "--", color=patches[0].get_edgecolor(),
                linewidth=1)
    ax.plot([], [], "k--", linewidth=1, label="bell curve of each axis")
    ax.set_xlabel(f"value − mean ({f['unit']})")
    ax.set_ylabel("Density")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
    sensor_title(fig, f"Histogram — {f['id']} (bell shape = random noise)", f, fontsize=10)
    fig.text(0.01, 0.01, f"Condition: {f['condition']}", fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def make_histogram_all(f, runs, path):
    """E1, E2: one histogram for all runs together. The mean of each run is taken away first, so a small
    difference of the means between the runs does not make the bell wider."""
    cols = f["columns"]
    df = pd.concat([x["df"][cols] - x["df"][cols].mean() for x in runs], ignore_index=True)
    n = len(runs)
    g = dict(f, chip=used_sensor(f, runs), id=f"{f['id']}: all runs" if n > 1 else f["id"],
             condition=f"{n} run{'s' if n > 1 else ''} together, {f['condition']}")
    make_histogram_panels(df, g, path)


def make_histogram_panels(df, f, path):
    """One histogram per axis (value − mean) with its own bell curve: bars on the curve = random noise."""
    cols = f["columns"]
    fig, axes = plt.subplots(1, len(cols), figsize=(11, 3.8))
    for ax, c, color in zip(axes, cols, ("tab:blue", "tab:orange", "tab:green")):
        v = df[c] - df[c].mean()
        s = df[c].std()
        # each panel shows ±5 std of its own axis; single big spikes would squeeze the bell otherwise
        ax.hist(v, bins=60, range=(-5 * s, 5 * s), histtype="stepfilled", density=True,
                color=color, alpha=0.45, label="measured")
        xx = np.linspace(-5 * s, 5 * s, 300)
        ax.plot(xx, np.exp(-xx ** 2 / (2 * s * s)) / (s * np.sqrt(2 * np.pi)), "k--", linewidth=1, label="bell curve")
        ax.set_xlim(-5 * s, 5 * s)
        out = int((v.abs() > 5 * s).sum())
        ax.set_title(f"{c}: std {fixed_num(s, f['short'])} {f['unit']}"
                     + (f"\n{out} value{'s' if out > 1 else ''} outside ±5 std (spikes)" if out else ""), fontsize=9)
        ax.set_xlabel(f"value − mean ({f['unit']})")
        ax.xaxis.set_major_locator(plt.MaxNLocator(5))  # fewer labels, so they do not touch between the panels
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Density")
    axes[0].legend(fontsize=7, loc="upper left")
    sensor_title(fig, f"Histogram — {f['id']} (bars on the bell curve = random noise)", f, fontsize=10)
    fig.text(0.01, 0.01, f"Condition: {f['condition']}", fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=GRAPH_DPI)
    plt.close(fig)


def used_sensor(f, runs):
    """Chip PX4 used during the runs; per run if it changed between runs."""
    active = [x.get("active") for x in runs]
    if not any(active):
        return f["sensor_name"]
    if len(set(active)) == 1:
        return active[0]
    return ", ".join(f"run {x['k']}: {x.get('active')}" for x in runs)


def sensor_title(fig, text, f, runs=None, fontsize=12):
    """Graph title with the sensor (chip) on the line below, so it is clear which datasheet applies."""
    chip = used_sensor(f, runs) if runs else (f.get("chip") or f["sensor_name"])
    chip = re.sub(r" \(\d+\)", "", chip)  # "ICM-42688-P (2490378)" -> "ICM-42688-P"
    fig.suptitle(f"{text}\nSensor: {chip}", fontsize=fontsize)


def verdict_line(f, auto, why):
    """One verdict line. If the user chose another verdict than the rule gives, the rule result is shown too."""
    final = f.get("verdict", auto)
    if final == auto:
        return f"**{auto}:** {why}"
    return f"**{final}** (by the rule it would be {auto}: {why})"


MAG_TYPES = {0: "0 (Automatic)", 1: "1 (Magnetic heading)", 5: "5 (None)", 6: "6 (Init)"}


def mag_type(params_path):
    """EKF2_MAG_TYPE from the saved parameters, as text, or None."""
    try:
        for line in Path(params_path).read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition(" ")
            if name == "EKF2_MAG_TYPE":
                v = int(float(value))
                return MAG_TYPES.get(v, str(v))
    except OSError:
        pass
    return None


def make_report(f, runs):
    """Report for the whole experiment (all runs so far)."""
    r0 = runs[0]["r"]
    # E3: show that the EKF did not change the magnetometer data (value from the saved parameters)
    mag_row = f"| `EKF2_MAG_TYPE` | {f['mag_type']} |\n" if f["short"] in STEPS and f.get("mag_type") else ""
    data = "\n".join(f"- Run {x['k']}{step_name(f, x['k'])}: [`{x['csv']}`]({x['csv']}), {x['r']['count']} messages in "
                     f"{x['r']['duration']:.1f} s (~{x['r']['hz']:.1f} Hz)" for x in runs)
    rows = ["| Run | Column | Mean | Std | Min | Max | Peak-to-peak |", "| --- | --- | --- | --- | --- | --- | --- |"]
    if f["short"] in STEPS:  # E3: the step table below already has the mean |B| of each step
        rows = []
    if f["short"] == "gps":  # E5: no mean, it is 0 by definition (the position is from the mean position)
        rows = ["| Run | Column | Std | Min | Max | Peak-to-peak |", "| --- | --- | --- | --- | --- | --- |"]
    if f["short"] == "accel":  # E2: |a| is in the check table
        rows = ["| Run | Column | Mean | Std | Min | Max | Peak-to-peak |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for x in (runs if rows else []):
        for c in stat_columns(f):
            d = x["df"][c]
            if f["short"] == "accel":
                if c == "acc_norm":
                    continue
                vals = [fixed_num(v, "accel") for v in (d.mean(), d.std(), d.min(), d.max(), d.max() - d.min())]
            elif c == "temperature_c":  # E4: the chip gives the temperature in 0.01 °C steps
                vals = [f"{v:.2f}" for v in (d.mean(), d.std(), d.min(), d.max(), d.max() - d.min())]
            elif f["short"] == "gps":
                vals = [gps_num(v, c) for v in (d.std(), d.min(), d.max(), d.max() - d.min())]
            elif f["short"] in FIXED_DECIMALS:
                vals = [fixed_num(v, f["short"]) for v in (d.mean(), d.std(), d.min(), d.max(), d.max() - d.min())]
            else:
                vals = [mean_num(c, d.mean()), num(d.std()), num(d.min()), num(d.max()), num(d.max() - d.min())]
            rows.append(f"| {x['k']}{step_name(f, x['k'])} | {c} | " + " | ".join(vals) + " |")
    if f["short"] == "accel":
        yn = {True: "yes", False: "no", None: "unknown"}
        rows += ["", f"Check against the plan (limit = {E2_LIMIT_FACTOR:g} × datasheet for the IMU that PX4 used):", "",
                 "| Run | IMU | Std X / Y / Z (m/s²) | × datasheet X / Y / Z | Limit X / Y / Z (m/s²) | Std OK "
                 "| Mean \\|a\\| (m/s²) | Gravity OK |",
                 "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in e2_checks(runs):
            lim = " / ".join(fixed_num(v, "accel") for v in r["limits"]) if r["limits"] else "–"
            ratio = " / ".join(f"{v:.2f}×" for v in r["ratio"]) if r["ratio"] else "–"
            rows.append(f"| {r['run']} | {r['chip']} | {' / '.join(fixed_num(v, 'accel') for v in r['std'])} "
                        f"| {ratio} | {lim} | {yn[r['std_ok']]} | {fixed_num(r['norm'], 'accel')} "
                        f"| {yn[r['gravity_ok']]} |")
        rows += ["", "- **× datasheet:** the std divided by the expected std from the datasheet (datasheet × 10). "
                     "1.00× = exactly as in the datasheet.",
                 f"- **Std OK:** every axis is below its limit ({E2_LIMIT_FACTOR:g} × datasheet for this IMU).",
                 f"- **Gravity OK:** the mean total acceleration |a| = sqrt(xacc² + yacc² + zacc²) is between {G0 - E2_GRAVITY_LIMIT:.3f} and "
                 f"{G0 + E2_GRAVITY_LIMIT:.3f} m/s² ({G0:.3f} ± {E2_GRAVITY_LIMIT:g}, PX4 calibrates the "
                 "accelerometer to this value).",
                 "- Std OK and Gravity OK **yes** = As expected, a **no** there = Deviation. **unknown** = the IMU "
                 "was not found (repeat the run).",
                 "", f"![Summary]({f['id']}_summary.png)",
                 "", "*Summary: the std of each axis in each run. Each axis has its own expected std (dashed line) "
                     "and its own limit (red line) from the datasheet. Below the red line = OK.*"]
    if f["short"] == "baro":
        yn = {True: "yes", False: "no"}
        lim = E4_LIMIT_FACTOR * BARO_NOISE
        rows += ["", f"Check against the plan (limit = {E4_LIMIT_FACTOR:g} × datasheet = {lim:.3f} hPa, "
                     f"about {lim * M_PER_HPA:.2f} m):", "",
                 "| Run | Std (hPa) | × datasheet | Std (m of height) | Std OK |", "| --- | --- | --- | --- | --- |"]
        rows += [f"| {r['run']} | {fixed_num(r['std'], 'baro')} | {r['ratio']:.2f}× | {r['std'] * M_PER_HPA:.2f} "
                 f"| {yn[r['std_ok']]} |" for r in e4_checks(runs)]
        rows += ["", f"- **× datasheet:** the std divided by the noise from the MS5611 datasheet ({BARO_NOISE} hPa). "
                     "1.00× = exactly as in the datasheet.",
                 f"- **Std (m of height):** the same std as a height. Near the ground 1 hPa is about "
                     f"{M_PER_HPA} m, so std × {M_PER_HPA}.",
                 "- **Std OK:** yes = below the limit.",
                 "", f"![Summary]({f['id']}_summary.png)",
                 "", "*Summary. Left: the std of each run; below the red line = OK, the dashed line is the "
                     "datasheet value. Right: the pressure over time (10 s average); a slow change means the room "
                     "pressure changed, a jump means for example a door was opened.*"]
    if f["short"] == "gps":
        rows.append("\n`east_m`, `north_m` = position in metres from the mean position of the run, "
                    "computed from `lat`, `lon` in the CSV.")
        yn = {True: "yes", False: "no", None: "no data"}
        lim = E5_LIMIT_FACTOR * GPS_CEP
        rows += ["", f"Check against the plan (limit = {E5_LIMIT_FACTOR:g} × datasheet = {lim:g} m CEP):", "",
                 "| Run | CEP (m) | × datasheet | CEP OK | Samples without 3D fix "
                 "| Max distance (m) | `h_acc`, median (max) (m) | Satellites, mean (min) | PX4 would use the GPS |",
                 "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in e5_checks(runs):
            ratio = "–" if np.isnan(r["cep"]) else f"{r['ratio']:.2f}×"
            sats = ("no data" if np.isnan(r["sats"])
                    else f"{gps_num(r['sats'], 'satellites_visible')} (min {r['sats_min']:.0f})")
            rows.append(f"| {r['run']} | {gps_num(r['cep'], 'east_m')} | {ratio} | {yn[r['cep_ok']]} "
                        f"| {r['no_fix']} | {gps_num(r['max_dist'], 'east_m')} "
                        f"| {gps_num(r['hacc_med'], 'h_acc_m')} ({gps_num(r['hacc_max'], 'h_acc_m')}) "
                        f"| {sats} | {r['px4_pct']:.0f} % |")
        rows += ["", "- **CEP:** half of the positions are closer to the mean position than this.",
                 f"- **× datasheet:** the CEP divided by {GPS_CEP:g} m from the Holybro M10 datasheet. "
                 "1.00× = exactly as in the datasheet.",
                 "- **CEP OK:** yes = below the limit.",
                 "- **Max distance:** the farthest position from the mean position of the run.",
                 "- **`h_acc`:** the GPS's own estimate of its position error (see [Terms](../../docs/sensor-testing-guide.md#terms)). "
                 "The GPS calculates it, it is not measured. Compare its median with the CEP (both are the typical "
                 "error) and its max with the max distance. If the CEP and the max distance are much bigger, the "
                 "GPS underestimates its error.",
                 "- **Samples without 3D fix:** samples with fix type below 3. They are not used for the "
                 "position. Fix types: see [GPS fix types](../../docs/sensor-testing-guide.md#gps-fix-types).",
                 f"- **PX4 would use the GPS:** how much of the time PX4 would accept this GPS. PX4 uses the GPS only "
                 f"if all three are true: 3D fix, at least {GPS_REQ_NSATS} satellites, and the GPS's own estimate "
                 f"of the position error (`h_acc`) is {GPS_REQ_EPH:g} m or less (PX4 parameters `EKF2_REQ_FIX`, `EKF2_REQ_NSATS`, "
                 "`EKF2_REQ_EPH`). A bigger `h_acc` means a worse position.",
                 "", f"![Summary]({f['id']}_summary.png)",
                 "", "*Summary: the CEP of each run. Below the red line = OK. The dashed line is the datasheet "
                     "value.*",
                 "", f"![Position, all runs]({f['id']}_position.png)",
                 "", "*Each run around its own mean position. The CEP circle should be inside the red one.*"]
    if f["short"] == "gyro":
        rows += ["", f"Check against the plan (limit = {E1_LIMIT_FACTOR:g} × datasheet for the IMU that PX4 used):", "",
                 "| Run | IMU | Std X / Y / Z (rad/s) | × datasheet X / Y / Z | Limit (rad/s) | Std OK |",
                 "| --- | --- | --- | --- | --- | --- |"]
        yn = {True: "yes", False: "no", None: "unknown"}
        rows += [f"| {r['run']} | {r['chip']} | {' / '.join(gyro_num(v) for v in r['std'])} "
                 f"| {' / '.join(f'{v:.2f}×' for v in r['ratio']) if r['ratio'] else '–'} "
                 f"| {format(r['limit'], '.5f') if r['limit'] else '–'} | {yn[r['std_ok']]} |" for r in e1_checks(runs)]
        rows += ["", "- **× datasheet:** the std divided by the expected std from the datasheet (datasheet × 10). "
                     "1.00× = exactly as in the datasheet.",
                 f"- **Std OK:** all axes are below the limit ({E1_LIMIT_FACTOR:g} × datasheet for this "
                     "IMU). **yes** = As expected, **no** = Deviation. **unknown** = the IMU was not found "
                     "(repeat the run).",
                 "", f"![Summary]({f['id']}_summary.png)",
                 "", "*Summary: the std of each axis in each run. Below the red line = OK. The dashed line is the "
                     "expected std from the datasheet.*"]
    if f["short"] in STEPS:
        st_rows = heading_steps(f, runs)
        yn = {True: "yes", False: "no"}
        rows += ["", "Per step, compared with the first baseline (heading = atan2(−y, x)):", "",
                 f"| Step | Mean \\|B\\| (gauss) | \\|B\\| change (gauss) | Heading change (°) "
                 f"| Heading > {E3_HEADING_LIMIT:g}° | \\|B\\| > {E3_FIELD_LIMIT:g} gauss |",
                 "| --- | --- | --- | --- | --- | --- |"]
        rows += [f"| {r['step']} | {fixed_num(r['mean_B'], 'mag')} | {r['dB']:+.4f} | {r['dH']:+.1f} "
                 f"| {yn[r['heading_big']]} | {yn[r['field_big']]} |" for r in st_rows]
        n_steps = len(STEPS[f["short"]])
        not_yet = "none" if len(runs) == n_steps else f"none yet ({len(runs)} of {n_steps} steps done)"
        first = {k: next((r["step"] for r in st_rows if r["step"] != "baseline" and r[k]), not_yet)
                 for k in ("heading_big", "field_big")}
        last = st_rows[-1]
        back = yn[not (last["heading_big"] or last["field_big"])] if len(runs) == n_steps else "not measured yet"
        rows += ["", f"- **Heading > {E3_HEADING_LIMIT:g}°:** the heading is clearly wrong. "
                     f"First at: **{first['heading_big']}**.",
                 f"- **\\|B\\| > {E3_FIELD_LIMIT:g} gauss:** PX4 would treat the magnetometer as bad "
                 f"(`EKF2_MAG_CHK_STR`). First at: **{first['field_big']}**.",
                 f"- **Recovery:** at the second baseline both changes are back within the limits: **{back}**."]
        rows += ["", f"![Steps]({f['id']}_steps.png)",
                 "", f"*Steps: the heading change and the |B| change of each step, compared with the first baseline. "
                     f"Inside the green band = within the limit ({E3_HEADING_LIMIT:g}° and {E3_FIELD_LIMIT:g} gauss). "
                     "The heading change should grow as the magnet comes closer, and both should go back to 0 at "
                     "the second baseline.*",
                 "", f"![Whole test]({f['id']}_timeline.png)",
                 "", "*Whole test: the heading change and |B| over time, all steps one after another. Each step "
                     "should be flat; the jumps between the steps show the effect of the magnet.*"]
    cap_run = ""
    if f["short"] in ("gyro", "accel"):
        rows += ["", f"![Histogram, all runs]({f['id']}_hist.png)",
                 "", "*Histogram: how often each noise value occurs, all runs together, one panel per axis. If the "
                     "bars follow the dashed bell curve, the noise is random.*"]
        cap_run = ("\n\n*Run graph: the values over the whole run. The blue line (1 s average) should stay near the "
                   "dashed mean line, inside the light blue band. If it leaves the band, something moved. Short spikes in "
                   "the raw values mean a short disturbance.*")
    if f["short"] == "gps":
        cap_run = ("*Run graph: the position, `h_acc`, the satellites and the fix type over time; a jump in "
                   "the position or fewer satellites show a problem with the signal, and a gap in the position means "
                   "no 3D fix. Fix type 4 = 3D fix with corrections.*")
    if f["short"] == "baro":
        cap_run = ("\n\n*Run graph. Top: the pressure and its 10 s average (black line). The right axis shows "
                   "the pressure as a height change. A slow change means the room pressure changed, a jump means, "
                   "for example, that a door was opened. Bottom: the barometer temperature. It can slowly rise "
                   "while the board warms up.*")
    # graphs per run: each in a block that can be opened and closed (works on GitHub and in VS Code)
    per_run = []
    for x in runs:
        imgs = [f"![Run {x['k']}]({x['png']})" if x.get("png") else "",
                f"![Run {x['k']} histogram]({x['hist']})" if x.get("hist") else ""]
        imgs = [i for i in imgs if i]
        if imgs:
            per_run.append((x, "\n\n".join(imgs)))
    cap = cap_run.strip() + "\n\n" if cap_run else ""
    graphs = ""
    if len(runs) == 1 and per_run:  # only one run: the graph is shown directly
        graphs = "### Run graph\n\n" + cap + per_run[0][1]
    elif per_run:
        graphs = "### Run graphs (click to open)\n\n" + cap + "\n\n".join(
            f"<details>\n<summary>Run {x['k']}{step_name(f, x['k'])}</summary>\n\n{imgs}\n\n</details>"
            for x, imgs in per_run)
    if f["short"] == "gyro":  # E1: only the limit of the IMU that PX4 used, with a link to the plan
        lim = [r for r in e1_checks(runs) if r["limit"]]
        exp = (f"the std of every axis is not more than {lim[0]['limit']:.5f} rad/s "
               f"({E1_LIMIT_FACTOR:g} × datasheet for {lim[0]['chip']})." if lim else f["expected"])
        auto, why = e1_verdict(runs)
        verdict_block = (f"## Verdict\n\nExpected ([plan](../../docs/measurement-plan.md#e1-gyroscope-noise)): {exp}"
                         f"\n\n{verdict_line(f, auto, why)}\n")
    elif f["short"] == "accel":  # E2: only the limits of the IMU that PX4 used, with a link to the plan
        lim = [r for r in e2_checks(runs) if r["limits"]]
        if lim:
            lx, ly, lz = (fixed_num(v, "accel") for v in lim[0]["limits"])
            exp = (f"the std is not more than X {lx}, Y {ly}, Z {lz} m/s² ({E2_LIMIT_FACTOR:g} × datasheet for "
                   f"{lim[0]['chip']}), and the mean |a| is {G0:.3f} ± {E2_GRAVITY_LIMIT:g} m/s².")
        else:
            exp = f["expected"]
        auto, why = e2_verdict(runs)
        verdict_block = (f"## Verdict\n\nExpected ([plan](../../docs/measurement-plan.md#e2-accelerometer-noise)): {exp}"
                         f"\n\n{verdict_line(f, auto, why)}\n")
    elif f["short"] == "gps":  # E5
        exp = (f"3D fix the whole time, and the CEP is not more than {E5_LIMIT_FACTOR * GPS_CEP:.1f} m "
               f"({E5_LIMIT_FACTOR:g} × datasheet for Holybro M10).")
        auto, why = e5_verdict(runs)
        verdict_block = (f"## Verdict\n\nExpected ([plan](../../docs/measurement-plan.md#e5-gps-position-stability)): "
                         f"{exp}\n\n{verdict_line(f, auto, why)}\n")
    elif f["short"] in STEPS:  # E3
        exp = (f"at 40 cm the heading changes less than {E3_HEADING_LIMIT:g}° and |B| less than {E3_FIELD_LIMIT:g} "
               "gauss; the closer the magnet, the bigger the heading change; after the magnet is removed, both are back "
               "within these limits.")
        auto, why = e3_verdict(f, runs)
        verdict_block = (f"## Verdict\n\nExpected ([plan](../../docs/measurement-plan.md#e3-magnetic-interference)): "
                         f"{exp}\n\n{verdict_line(f, auto, why)}\n")
    elif f["short"] == "baro":  # E4
        lim = E4_LIMIT_FACTOR * BARO_NOISE
        exp = (f"the std of the pressure is not more than {lim:.3f} hPa, about "
               f"{lim * M_PER_HPA:.2f} m of height ({E4_LIMIT_FACTOR:g} × datasheet for MS5611).")
        auto, why = e4_verdict(runs)
        verdict_block = (f"## Verdict\n\nExpected ([plan](../../docs/measurement-plan.md#e4-barometer-stability)): {exp}"
                         f"\n\n{verdict_line(f, auto, why)}\n")
    else:
        verdict_block = (f"## Expected result and verdict\n\nExpected: {f['expected']}"
                         f"\n\n**Verdict:** {f.get('verdict', VERDICTS[0])}\n")
    notes_block = f"\n## Notes\n\n{f['notes']}\n" if f.get("notes") else ""  # only if something was written
    return f"""# {f['name']}

## Experiment

| | |
| --- | --- |
| ID | `{f['id']}` |
| Date, time | {f['start']:%Y-%m-%d %H:%M} – {runs[-1]['end']:%H:%M} |
| Runs | {len(runs)} of {f['total']} |
| Sensor | {used_sensor(f, runs)} |
| Measured | {f['quantity']} ({f['unit']}) |
| MAVLink message | {r0['msg']}, requested {r0['requested_hz']:g} Hz |

## Setup

| | |
| --- | --- |
| Location | {f['location']} |
| Connection | {f['connection']}, port `{f['port']}` |
| Firmware | {f.get('firmware', 'not recorded')} |
| GPS module | {f['gps_module']} |
| Wiring | [wiring diagram]({WIRING_DIAGRAM}) |
| PX4 parameters | [params.txt](params.txt) |
{mag_row}
## Procedure

{f['procedure']}

## Data

{data}

Columns and units: see [Data (CSV columns)](../../docs/sensor-testing-guide.md#data-csv-columns) in the sensor testing guide.

## Results

{chr(10).join(rows)}

{graphs}

{verdict_block}
{notes_block}"""


def show_gps_status(connected):
    if connected:
        st.success("GPS module: connected. The magnetometer in the GPS module is used.")
    else:
        st.warning("GPS module: not connected. There is no magnetometer data.")


# ---------- Page ----------

st.set_page_config(page_title="Sensor experiment", page_icon=":material/sensors:", layout="wide")
st.markdown("<style>[data-testid='stMainBlockContainer'] {max-width: 1100px;}</style>",  # not wider than 1000 px
            unsafe_allow_html=True)
st.title("Sensor experiment")
st.caption("Pixhawk sensors · close other programs that use the Pixhawk port (e.g. QGroundControl) before you start")

gps_missing = st.session_state.get("gps_connected") is False
NEEDS_GPS = ("gps", "mag")  # GPS experiment and E3: the only magnetometer PX4 uses is in the GPS module


# GPS module status, checked again every 5 s (also notices plugging / unplugging)
@st.fragment(run_every=5)
def gps_status(port, baud):
    if port is None:
        return
    # Changing something in the form also redraws this part. Then just show the last
    # known status, so the page reacts at once; the real check runs every 5 s.
    known = st.session_state.get("gps_connected")
    if known is not None and time.time() - st.session_state.get("gps_checked_at", 0) < 4:
        show_gps_status(known)
        return
    try:
        connected = detect_gps_module(port, baud, seconds=1.5)
    except Exception as e:
        st.error(f"Could not check the GPS module: {e}")
        return
    st.session_state["gps_checked_at"] = time.time()
    if connected is None:  # port busy right now: keep the last known status
        connected = st.session_state.get("gps_connected")
        if connected is None:
            return
    if st.session_state.get("gps_connected") != connected:
        st.session_state["gps_connected"] = connected
        st.rerun(scope="app")  # update the experiment list and the Start button
    show_gps_status(connected)


# ---------- Connection ----------

with st.container(border=True):
    st.markdown("**Connection**")
    c1, c2, c3 = st.columns([1.3, 1.8, 0.2], vertical_alignment="bottom")  # Port starts where "Number of runs" does
    link = detect_link()  # switch Link when the connected device changes (USB cable or telemetry radio)
    if link and link != st.session_state.get("detected_link"):
        st.session_state["connection"] = list(CONNECTIONS)[1 if link == "radio" else 0]
    st.session_state["detected_link"] = link
    st.session_state.setdefault("connection", list(CONNECTIONS)[0])
    connection = c1.segmented_control(
        "Link", list(CONNECTIONS), key="connection",
        format_func=lambda c: "USB" if c.startswith("USB") else "Telemetry radio") or list(CONNECTIONS)[0]
    baud = CONNECTIONS[connection]
    ports = find_ports(radio=not connection.startswith("USB"))
    c3.button(":material/refresh:", help="Refresh", width="stretch")
    if ports:
        port = c2.selectbox("Port", list(ports), format_func=ports.get)
    else:
        c2.warning("No ports found")
        port = None
    if port == SIM_PORT:
        st.info("Simulation mode: data comes from PX4 SITL")
    gps_status(port, baud)

# ---------- Experiment ----------

with st.container(border=True):
    st.markdown("**Experiment**")
    c1, c2, c3 = st.columns([1.3, 1, 1])
    name = c1.selectbox("Experiment", list(EXPERIMENTS),
                        format_func=lambda n: f"{n} (no GPS module)" if gps_missing and EXPERIMENTS[n][1] in NEEDS_GPS
                        else n)
    sensor, short, quantity, unit, columns = EXPERIMENTS[name]
    if short in STEPS:  # fixed steps from the plan
        n_runs = c2.selectbox("Number of runs", [len(STEPS[short])], disabled=True, key="n_steps")
    else:
        n_runs = c2.selectbox("Number of runs", list(range(1, 11)), index=PLAN_DEFAULTS[short][0] - 1,
                              key=f"n_runs_{short}")
    def min_duration(key=f"minutes_{short}"):
        """0 (or less than 0.5) is replaced by the shortest duration, 0.5 min."""
        if st.session_state[key] < MIN_MINUTES:
            st.session_state[key] = MIN_MINUTES
    st.session_state.setdefault(f"minutes_{short}", PLAN_DEFAULTS[short][1])  # default from the plan
    minutes = c3.number_input("Duration, min", min_value=0.0, step=0.5,
                              key=f"minutes_{short}", on_change=min_duration,
                              help=f"Default from the measurement plan. Shortest: {MIN_MINUTES:g} min")
    location = st.segmented_control("Location", LOCATIONS, default=LOCATIONS[0], key="location") or LOCATIONS[0]
    hz = SENSORS[sensor]["hz"]  # fixed rate per sensor, set in sensor_capture.py
    expected = EXPECTED.get(name, "not defined yet")
    st.caption(f"Data: {SENSORS[sensor]['msg']} at {hz} Hz"
               + (" · Steps: " + " → ".join(STEPS[short]) if short in STEPS else ""))
    st.caption(f"Expected: {expected}")
    needs_gps = short in NEEDS_GPS and gps_missing
    if needs_gps:
        st.warning("This experiment needs the GPS module. Connect it and try again.")

series = st.session_state.get("series")  # experiment in progress (more runs to do)
if "flash" in st.session_state:  # message from the last run
    kind, text = st.session_state.pop("flash")
    getattr(st, kind)(text)
if "warn" in st.session_state:  # extra warning from the last run (shown even after finish)
    st.warning(st.session_state.pop("warn"))
can_start = port is not None and not needs_gps

# ---------- Live view (nothing is saved) ----------

# columns shown in the live view
LIVE = {"gyro": ["xgyro", "ygyro", "zgyro"], "accel": ["xacc", "yacc", "zacc", "acc_norm"],
        "mag": ["mag_norm", "heading_deg", "xmag", "ymag", "zmag"],
        "baro": ["pressure_hpa", "height_change_m", "temperature_c"], "gps": ["east_m", "north_m", "h_acc_m", "satellites_visible", "fix_type"]}


def stop_live():
    """Stop the live view and free the port (before a run starts)."""
    reader = st.session_state.pop("live", None)
    if reader:
        reader.stop()


@st.fragment(run_every=0.5)
def live_view(short, unit):
    reader = st.session_state.get("live")
    if reader is None:
        return
    if reader.error:
        st.error(f"Live view: {reader.error}")
        return
    rows = list(reader.rows)
    if not rows:
        st.caption("Live view: waiting for data...")
        return
    df = pd.DataFrame(rows, columns=reader.header)
    df["t"] = (df["time_usec"] - df["time_usec"].iloc[-1]) / 1e6  # seconds, 0 = now
    if short == "mag":
        df["mag_norm"] = np.sqrt(df["xmag"] ** 2 + df["ymag"] ** 2 + df["zmag"] ** 2)
        df["heading_deg"] = np.degrees(np.arctan2(-df["ymag"], df["xmag"])) % 360
    if short == "accel":
        df["acc_norm"] = np.sqrt(df["xacc"] ** 2 + df["yacc"] ** 2 + df["zacc"] ** 2)
    if short == "baro":  # height change since the live view started
        p0 = reader.first[reader.header.index("pressure_hpa")]
        df["height_change_m"] = -M_PER_HPA * (df["pressure_hpa"] - p0)
    if short == "gps":  # metres from the newest position
        last = df[df["fix_type"] >= 3].tail(1)
        ref = (last["lat"].iloc[0] / 1e7, last["lon"].iloc[0] / 1e7) if len(last) else None
        df = gps_metres(df, ref)
    cols = LIVE[short]
    for i in range(0, len(cols), 3):  # max 3 values per row
        for col, c in zip(cols[i:i + 3], st.columns(3)):
            c.metric(col, f"{num(df[col].iloc[-1])} {UNITS.get(col, unit)}")
            c.line_chart(df.set_index("t")[col], height=160)


with st.container(border=True):
    live_on = st.toggle("Live view", key="live_on", disabled=port is None or needs_gps,
                        help="Show the data live (last 30 s). Nothing is saved. It stops while a run is recorded.")
    if live_on and port is not None and not needs_gps:
        if getattr(st.session_state.get("live"), "key", None) != (sensor, port, baud):
            stop_live()
            st.session_state["live"] = LiveReader(sensor, port, baud)
            st.session_state["live"].key = (sensor, port, baud)
        live_view(short, unit)
    else:
        stop_live()


def record_run(sr):
    """Record the next run of the series sr and update the report."""
    stop_live()  # the live view keeps the port
    k = len(sr["runs"]) + 1
    f = sr["f"]
    run_dir = sr["folder"] / f"run{k}"
    base = f"{f['id']}_run{k}"
    bar = st.progress(0.0, text=f"Run {k} of {f['total']}{step_name(f, k)}: connecting...")
    active = active_sensor(f["short"], f["port"], f["baud"])
    if active and f["port"] == SIM_PORT:  # no real chip in the simulation
        active += " (simulated)"
    if active == "none":  # E3 without a magnetometer measures nothing
        st.session_state["flash"] = ("error", "PX4 uses no magnetometer. Connect the GPS module, "
                                              "restart the Pixhawk and try again.")
        return
    if active:
        st.info(f"Active sensor: {active}")
    # A click on Stop reruns the page, and Streamlit interrupts the recording here
    st.button("Stop", icon=":material/stop:", key=f"stop_{f['id']}_{k}", help="Stop this run. Its data is not saved.")
    stopped = True
    try:
        r = capture(f["sensor"], f["minutes"], str(run_dir / f"{base}.csv"), f["port"], f["hz"], baud=f["baud"],
                    progress=lambda p: bar.progress(p, text=f"Run {k} of {f['total']}: recording... {p:.0%}"))
        stopped = False
    except Exception as e:
        stopped = False
        shutil.rmtree(run_dir, ignore_errors=True)
        st.session_state["flash"] = ("error", f"Run {k} failed: {e}")
        return
    finally:
        if stopped:  # first run of a new experiment: remove the whole folder
            shutil.rmtree(run_dir if sr["runs"] else sr["folder"], ignore_errors=True)
            if not sr["runs"]:  # nothing saved: no experiment in progress
                st.session_state.pop("series", None)
                st.session_state.pop("last", None)
            st.session_state["flash"] = ("warning", f"Run {k} stopped. Its data is not saved.")
    df = pd.read_csv(r["csv_path"])
    if f["short"] == "mag":
        df["mag_norm"] = np.sqrt(df["xmag"] ** 2 + df["ymag"] ** 2 + df["zmag"] ** 2)
        df["heading_deg"] = np.degrees(np.arctan2(-df["ymag"], df["xmag"])) % 360
    if f["short"] == "accel":
        df["acc_norm"] = np.sqrt(df["xacc"] ** 2 + df["yacc"] ** 2 + df["zacc"] ** 2)
    if f["short"] == "baro":  # higher pressure = lower height
        df["height_change_m"] = -M_PER_HPA * (df["pressure_hpa"] - df["pressure_hpa"].mean())
    if f["short"] == "gps":
        df = gps_metres(df)
    g = dict(f, chip=active, id=f"{f['id']} — run {k} of {f['total']}{step_name(f, k)}",
             condition=f"run {k} of {f['total']}{step_name(f, k)}, {f['condition']}")
    png = None
    if f["short"] not in STEPS:  # E3: one timeline for the whole test instead of a graph per step
        png = f"run{k}/{base}.png"
        make_graph(df, g, sr["folder"] / png)
    hist = None  # E1, E2: one histogram for all runs, made below
    sr["runs"].append({"k": k, "r": r, "df": df, "end": datetime.now(), "active": active,
                       "csv": f"run{k}/{base}.csv", "png": png, "hist": hist})
    if f["short"] == "accel":
        make_accel_summary_graph(f, sr["runs"], sr["folder"] / f"{f['id']}_summary.png")
    if f["short"] == "gyro":
        make_summary_graph(f, sr["runs"], sr["folder"] / f"{f['id']}_summary.png")
    if f["short"] in ("gyro", "accel"):
        make_histogram_all(f, sr["runs"], sr["folder"] / f"{f['id']}_hist.png")
    if f["short"] == "baro":
        make_baro_summary_graph(f, sr["runs"], sr["folder"] / f"{f['id']}_summary.png")
    if f["short"] == "gps":
        make_gps_summary_graph(f, sr["runs"], sr["folder"] / f"{f['id']}_summary.png")
        make_gps_all_graph(f, sr["runs"], sr["folder"] / f"{f['id']}_position.png")
    if f["short"] in STEPS:
        make_steps_graph(dict(f, chip=used_sensor(f, sr["runs"])), heading_steps(f, sr["runs"]), sr["folder"] / f"{f['id']}_steps.png")
        make_timeline_graph(f, sr["runs"], sr["folder"] / f"{f['id']}_timeline.png")
    (sr["folder"] / f"{f['id']}.md").write_text(make_report(f, sr["runs"]), encoding="utf-8")
    st.session_state["flash"] = ("success", f"Run {k} of {f['total']} saved to experiments/{f['id']}/run{k}/")
    if f["short"] == "gps" and (df["fix_type"] < 3).all():
        st.session_state["warn"] = (f"Run {k}: the GPS had no 3D fix, so there is no position. "
                                    "Go to the GPS repeater room or outdoors.")


def finish(sr):
    """Close the experiment: no more runs, clear message. The form keeps the chosen runs and minutes."""
    st.session_state["series"] = None
    n = len(sr["runs"])
    st.session_state["flash"] = ("success", f"Experiment {sr['f']['id']} finished: {n} run{'s' if n > 1 else ''} saved. "
                                            "The next Start begins a new experiment.")


if series is None:
    new = "Start new experiment" if "last" in st.session_state else "Start"
    if short in STEPS:  # E3: one step at a time, the magnet is moved between the steps
        label = f"{new} (step 1 of {n_runs}{step_name({'short': short}, 1)})"
    else:  # all runs are recorded one after another
        label = new if n_runs == 1 else f"{new} ({n_runs} runs)"
    start_button = st.empty()  # hidden while the runs are recorded
    if start_button.button(label, type="primary", icon=":material/play_arrow:", disabled=not can_start):
        start_button.empty()
        stop_live()  # the live view keeps the port
        exp_id = f"test_{short}_{datetime.now():%Y-%m-%d_%H%M}"
        folder = EXPERIMENTS_DIR / exp_id
        if folder.exists():
            st.error(f"{exp_id} already exists. Wait a minute and try again.")
            st.stop()
        folder.mkdir(parents=True)
        with st.spinner("Checking the firmware and the GPS module, reading PX4 parameters..."):
            try:
                autopilot, fw_version = firmware(port, baud)
                if autopilot != "PX4":
                    raise RuntimeError(f"the board runs {autopilot}, not PX4. Flash PX4 {PX4_VERSION}: see "
                                       "docs/setup/setup-and-recovery.md "
                                       "(Recovery procedure).")
                gps_connected = detect_gps_module(port, baud)  # check again right before recording
                if gps_connected is None:
                    gps_connected = st.session_state.get("gps_connected", False)
                save_params(port, folder / "params.txt", baud)
                ekf_mag = mag_type(folder / "params.txt")
            except Exception as e:
                shutil.rmtree(folder, ignore_errors=True)
                st.error(f"Could not start: {e}")
                st.stop()
        gps_module = "connected" if gps_connected else "not connected"
        fw = f"{autopilot} {fw_version or 'version unknown'}"
        if fw_version != PX4_VERSION:
            st.warning(f"Firmware: {fw}, but the plan is made for PX4 {PX4_VERSION}. "
                       "The recording goes on, the firmware is written in the report.")
        if port == SIM_PORT:  # make clear in the report and on the graphs that no real sensor was used
            connection = "Simulation (PX4 SITL), no real sensors"
        f = {"id": exp_id, "name": name, "sensor": sensor, "short": short, "quantity": quantity, "unit": unit,
             "columns": columns, "location": location, "start": datetime.now(),
             "connection": connection, "port": port, "baud": baud, "hz": hz, "minutes": minutes,
             "total": n_runs, "gps_module": gps_module, "firmware": fw, "mag_type": ekf_mag,
             "sensor_name": sensor_name(short, gps_connected) + (" (simulated)" if port == SIM_PORT else ""),
             "expected": expected, "notes": "",
             "procedure": (f"The Pixhawk lay still. The magnet was placed at the distance "
                           f"of each step from the GPS module ({' → '.join(STEPS[short])}), {minutes:g} min per step, "
                           f"while {SENSORS[sensor]['msg']} was recorded." if short in STEPS else
                           f"The {'GPS module' if short == 'gps' else 'Pixhawk'} was left still for {minutes:g} min "
                           f"per run while "
                           f"{SENSORS[sensor]['msg']} was recorded ({n_runs} run{'s' if n_runs > 1 else ''})."),
             "condition": f"{location}, Pixhawk still, {connection}, GPS module {gps_module}, {minutes:g} min"}
        series = {"f": f, "folder": folder, "runs": []}
        st.session_state["series"] = series  # kept if a run is stopped
        st.session_state["last"] = series
        for _ in range(1 if short in STEPS else n_runs):
            done = len(series["runs"])
            record_run(series)
            if len(series["runs"]) == done:  # the run failed: stop here
                break
        if len(series["runs"]) >= n_runs:
            finish(series)
        st.rerun()
else:
    f = series["f"]
    k = len(series["runs"]) + 1
    if f["short"] in STEPS:
        st.info(f"{f['name']}: {len(series['runs'])} of {f['total']} steps done. "
                f"Next step: {STEPS[f['short']][k - 1]}. Place the magnet (or remove it), then start.")
    else:
        st.info(f"{f['name']}: {len(series['runs'])} of {f['total']} runs done (a run was stopped or failed). "
                "Start the remaining runs or finish now.")
    c1, c2 = st.columns([1, 1])
    label = (f"Start step {k} of {f['total']}{step_name(f, k)}" if f["short"] in STEPS
             else f"Start runs {k}–{f['total']} of {f['total']}" if k < f["total"] else f"Start run {k} of {f['total']}")
    if c1.button(label, type="primary", icon=":material/play_arrow:", disabled=port is None):
        for _ in range(1 if f["short"] in STEPS else f["total"] - len(series["runs"])):
            done = len(series["runs"])
            record_run(series)
            if len(series["runs"]) == done:  # the run failed: stop here
                break
        st.session_state["last"] = series
        if len(series["runs"]) >= f["total"]:
            finish(series)
        st.rerun()
    if c2.button("Finish now", icon=":material/flag:", help="Stop here; the runs done so far are kept"):
        finish(series)
        st.rerun()

# ---------- Result of the last experiment ----------

if "last" in st.session_state and st.session_state["last"]["runs"]:
    last = st.session_state["last"]
    f = last["f"]
    box = st.container(border=True)
    box.subheader(f"{f['id']} ({len(last['runs'])} of {f['total']} runs)")
    g, t = box.columns([2, 1])
    if f["short"] in STEPS:
        g.image(str(last["folder"] / f"{f['id']}_steps.png"))
        g.image(str(last["folder"] / f"{f['id']}_timeline.png"))
    if f["short"] in ("gyro", "accel", "baro", "gps"):
        g.image(str(last["folder"] / f"{f['id']}_summary.png"))
    if f["short"] in ("gyro", "accel"):
        g.image(str(last["folder"] / f"{f['id']}_hist.png"))
    if f["short"] == "gps":
        g.image(str(last["folder"] / f"{f['id']}_position.png"))
    with_graphs = [x for x in last["runs"] if x.get("png")]
    tabs = g.tabs([f"Run {x['k']}{step_name(f, x['k'])}" for x in with_graphs]) if with_graphs else []
    for tab, x in zip(tabs, with_graphs):
        if x.get("png"):
            tab.image(str(last["folder"] / x["png"]))
        if x.get("hist"):
            tab.image(str(last["folder"] / x["hist"]))
    table = pd.DataFrame([{"run": x["k"], "column": c, "mean": x["df"][c].mean(), "std": x["df"][c].std(),
                           "p2p": x["df"][c].max() - x["df"][c].min()}
                          for x in last["runs"] for c in stat_columns(f)])
    t.dataframe(table, hide_index=True)
    if f["short"] in STEPS:
        t.dataframe(pd.DataFrame(heading_steps(f, last["runs"])).round(4), hide_index=True)

    rule = {"gyro": e1_verdict, "accel": e2_verdict, "baro": e4_verdict, "gps": e5_verdict,
            "mag": lambda runs: e3_verdict(f, runs)}.get(f["short"])  # verdict by the rule
    default = rule(last["runs"])[0] if rule else VERDICTS[0]
    verdict = t.selectbox("Verdict", VERDICTS, index=VERDICTS.index(f.get("verdict", default)),
                          key=f"verdict_{f['id']}_{len(last['runs'])}")  # new widget per experiment and number of runs
    notes = t.text_area("Notes", value=f.get("notes", ""), placeholder="Observations, problems, changes to the method "
                                              "(e.g. 'run 2: table touched at 13 s')")
    if t.button("Save to report", icon=":material/save:", use_container_width=True):
        f["verdict"], f["notes"] = verdict, notes.strip()  # kept if more runs are recorded later
        # write the whole report again: the Notes section is only there if notes were written
        (last["folder"] / f"{f['id']}.md").write_text(make_report(f, last["runs"]), encoding="utf-8")
        t.success("Saved to the report.")
