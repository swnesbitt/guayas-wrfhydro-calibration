"""calib6/compare: hourly series of one run -> RUN/series.csv (q_lacapilla link 2328, q_vinces link 2432 from
frxst_pts_out.txt; lake_inflow / lake_outflow / lake_level of lake 1 from LAKEOUT).   python extract_series.py RUN"""
import glob, os, sys
import numpy as np, pandas as pd, netCDF4 as nc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score6 import read_frxst
run = sys.argv[1]; Q = read_frxst(run)
rows = []
for f in sorted(glob.glob(f"{run}/*.LAKEOUT_DOMAIN1")):
    with nc.Dataset(f) as d:
        ids = np.asarray(d["feature_id"][:]) if "feature_id" in d.variables else np.array([1])
        i = int(np.nonzero(ids == 1)[0][0]) if (ids == 1).any() else 0
        rows.append((pd.Timestamp(os.path.basename(f)[:12]), float(d["inflow"][i]), float(d["outflow"][i]), float(d["water_sfc_elev"][i])))
L = pd.DataFrame(rows, columns=["time", "lake_inflow", "lake_outflow", "lake_level"]).set_index("time")
S = pd.concat([Q[2328].rename("q_lacapilla"), Q[2432].rename("q_vinces"), L], axis=1)
S.index.name = "time"; S.round(3).to_csv(f"{run}/series.csv"); print(run, len(S))
