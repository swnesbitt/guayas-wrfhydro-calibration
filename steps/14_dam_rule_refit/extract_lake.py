"""Hourly Daule-Peripa (lake 1) inflow / outflow / level for the whole run from LAKEOUT -> RUN/lake_hourly.csv
(run by run_season5d.sh before the bulky outputs are deleted).   python -I extract_lake.py RUN_DIR"""
import glob, os, sys
import netCDF4 as nc, numpy as np, pandas as pd
run = sys.argv[1]; rows = []
for f in sorted(glob.glob(f"{run}/*.LAKEOUT_DOMAIN1")):
    with nc.Dataset(f) as d:
        ids = np.asarray(d["feature_id"][:]) if "feature_id" in d.variables else np.array([1])
        i = int(np.nonzero(ids == 1)[0][0]) if (ids == 1).any() else 0
        rows.append((pd.Timestamp(os.path.basename(f)[:12]), float(d["inflow"][i]), float(d["outflow"][i]),
                     float(d["water_sfc_elev"][i])))
pd.DataFrame(rows, columns=["t", "inflow", "outflow", "elev"]).set_index("t").sort_index().to_csv(f"{run}/lake_hourly.csv")
print(len(rows), "LAKEOUT steps ->", f"{run}/lake_hourly.csv")
