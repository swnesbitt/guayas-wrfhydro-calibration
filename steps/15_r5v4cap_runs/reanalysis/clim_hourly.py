#!/usr/bin/env python
"""Hourly-flow percentiles of the r5v4cap reanalysis (Steve, 2026-12-05: compare the hourly forecast peak with percentiles of
HOURLY flow, not daily-mean).  Baseline: full years 2017-2025, every hour (UTC hour-ending stamps in flow/*.npz).
Writes clim/reach_clim_hourly.npz: pct (5,), p (n_r, 5) all-year, p_month (n_r, 12, 5) by calendar month, n_hours.
Return levels are unchanged (clim.py: hourly annual maxima).  Usage: PYTHONNOUSERSITE=1 .../py3/bin/python -I clim_hourly.py"""
import glob, os
from pathlib import Path
import numpy as np
RA = Path("/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap"); OUT = RA / "clim"
PCT = (50, 75, 90, 95, 99)
fs = [f for f in sorted(glob.glob(str(RA / "flow" / "*.npz"))) if "2017" <= Path(f).name[:4] <= "2025"]
Q = np.empty((len(fs) * 24, 3128), np.float32); mon = np.empty(len(fs) * 24, np.int8); k = 0
for f in fs:
    z = np.load(f); q = z["q"]; n = q.shape[0]
    Q[k:k + n] = q; mon[k:k + n] = int(Path(f).name[4:6]); k += n
Q = Q[:k]; mon = mon[:k]
print(f"{len(fs)} days, {k} hours, finite {np.isfinite(Q).mean():.4f}")
P = np.nanpercentile(Q, PCT, axis=0).T
PM = np.stack([np.nanpercentile(Q[mon == m], PCT, axis=0).T for m in range(1, 13)], 1)
tmp = OUT / ".reach_clim_hourly.tmp.npz"
np.savez_compressed(tmp, pct=np.array(PCT), p=P, p_month=PM, n_hours=k); os.chmod(tmp, 0o644); os.replace(tmp, OUT / "reach_clim_hourly.npz")
for nm, i in (("LaCapilla", 1520), ("Vinces", 1586)):
    print(nm, "hourly P50/P90/P99", np.round(P[i, [0, 2, 4]], 0))
