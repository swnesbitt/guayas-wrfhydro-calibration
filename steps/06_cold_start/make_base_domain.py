"""calib5 base domain = the uncalibrated full Guayas domain (domain/DOMAIN: refkdt 3, slope 0.1, all factors 1,
LKSATFAC 1000, Zmax 50 / Zinit 10 / Expon 3 / Coeff 1, Route_Link n as built) with WRF-RRI Hydro's dry cold start:
wrfinput.nc SMOIS set, per cell and per layer, to the wilting point smcwlt of soil_properties.nc (spatial soils are
on: SPATIAL_FILENAME = ./DOMAIN/soil_properties.nc).  wrfinput has no SH2O; HRLDAS cold start sets SH2O = SMOIS.
Water / no-soil cells (smcmax >= 0.999 or smcwlt <= 0) are left as they were.  Everything else is hard-linked.
    PYTHONNOUSERSITE=1 py3 -I make_base_domain.py   -> calib5/domains/base_dry (+ dry_start.json)
"""
import json, os, shutil, numpy as np, netCDF4 as nc
W = "/data/elnino-ec/a/snesbitt/wrfhydro"; SRC = f"{W}/domain/DOMAIN"; DST = f"{W}/calib5/domains/base_dry"
os.makedirs(DST, exist_ok=True)
for f in os.listdir(SRC):
    s, d = os.path.join(SRC, f), os.path.join(DST, f)
    if os.path.lexists(d): os.remove(d)
    if f == "wrfinput.nc": shutil.copyfile(s, d)
    else: os.link(s, d)
sp = nc.Dataset(f"{DST}/soil_properties.nc")
wlt = np.asarray(sp["smcwlt"][:])[0]; smx = np.asarray(sp["smcmax"][:])[0]; sp.close()      # (4, y, x)
with nc.Dataset(f"{DST}/wrfinput.nc", "a") as w:
    sm = np.asarray(w["SMOIS"][:]); before = sm[0].copy()
    land = (smx < 0.999) & (wlt > 0)
    sm[0] = np.where(land, wlt, sm[0]); w["SMOIS"][:] = sm
    w.setncattr("calib5_dry_start", "SMOIS = soil_properties.nc smcwlt (wilting point) on soil cells; WRF-RRI Hydro cold start")
info = {"layers": [dict(layer=k, land_cells=int(land[k].sum()), smois_before_mean=round(float(before[k][land[k]].mean()), 4),
                        smois_after_mean=round(float(wlt[k][land[k]].mean()), 4),
                        smois_before_range=[round(float(before[k][land[k]].min()), 4), round(float(before[k][land[k]].max()), 4)],
                        smois_after_range=[round(float(wlt[k][land[k]].min()), 4), round(float(wlt[k][land[k]].max()), 4)])
                   for k in range(4)]}
json.dump(info, open(f"{W}/calib5/domains/dry_start.json", "w"), indent=1); print(json.dumps(info, indent=1))
