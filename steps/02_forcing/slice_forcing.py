"""Cut full-domain LDASIN files to the Daule-Peripa calibration sub-domain (rows 83:115, cols 24:58 of the Guayas land
grid = d02 rows 185-216, cols 134-167; calib/subdomain/subdomain_plan.json).

    python -I slice_forcing.py SRC_DIR OUT_DIR START END      (hour stamps YYYYMMDDHH, inclusive)
"""
import os, sys
import numpy as np, pandas as pd, netCDF4 as nc
src, out, a, b = sys.argv[1:5]; os.makedirs(out, exist_ok=True)
R, C = slice(83, 115), slice(24, 58)
for t in pd.date_range(pd.Timestamp(a[:8] + "T" + a[8:]), pd.Timestamp(b[:8] + "T" + b[8:]), freq="h"):
    n = f"{t:%Y%m%d%H}.LDASIN_DOMAIN1"
    if not os.path.exists(f"{src}/{n}"): print("missing", n); continue
    with nc.Dataset(f"{src}/{n}") as d, nc.Dataset(f"{out}/{n}.tmp", "w", format="NETCDF4") as o:
        o.createDimension("Time", None); o.createDimension("south_north", 32); o.createDimension("west_east", 34)
        for k, v in d.variables.items():
            if v.ndim != 3: continue
            x = o.createVariable(k, "f4", ("Time", "south_north", "west_east"), zlib=True, complevel=2)
            x.units = getattr(v, "units", ""); x[0] = np.asarray(v[0, R, C], np.float32)
        o.source = getattr(d, "source", "") + " | sub-domain slice"
    os.chmod(f"{out}/{n}.tmp", 0o644); os.replace(f"{out}/{n}.tmp", f"{out}/{n}")
print("done")
