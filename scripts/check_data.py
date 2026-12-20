"""Check the CSV files of the experiments: samples, time between samples, empty values, repeated time stamps.

Start from the repository root folder (venv active):
    python scripts/check_data.py                  # all experiments
    python scripts/check_data.py test_baro_...    # one experiment
"""
import sys
from pathlib import Path

import pandas as pd

EXPERIMENTS_DIR = Path(__file__).parent.parent / "experiments"


def check(folder):
    print(folder.name)
    for csv in sorted(folder.glob("run*/*.csv")):
        d = pd.read_csv(csv)
        dt = d["time_usec"].diff().dropna() / 1000  # ms between samples (Pixhawk time)
        duration = d["host_time"].iloc[-1] - d["host_time"].iloc[0]
        print(f"  {csv.parent.name}: {len(d)} samples in {duration:.1f} s, "
              f"time between samples {dt.min():.0f}–{dt.max():.0f} ms, "
              f"empty values {int(d.isna().sum().sum())}, "
              f"repeated time stamps {int(d['time_usec'].duplicated().sum())}")


names = sys.argv[1:] or [p.name for p in sorted(EXPERIMENTS_DIR.glob("test_*")) if p.is_dir()]
for name in names:
    check(EXPERIMENTS_DIR / name)
