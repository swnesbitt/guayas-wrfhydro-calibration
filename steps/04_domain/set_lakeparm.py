"""Daule-Peripa level-pool first guess from the CELEC daily record 2013-2026 (RRI_forcing/DAM/daule_peripa_daily_celec.csv).
LkMxE 86.0 (max level), WeirE 85.0, OrificeE 70.4 (min level), LkArea 225 km2 (useful volume 3550 hm3 / 15.6 m),
OrificeA 25 m2 with OrificeC 0.6 (~210 m3/s median release at mid level), WeirL 500 m, WeirC 0.4,
ifd from the latest observed level.  The preprocessor's DEM-based values are kept in LAKEPARM.preprocessor.nc."""
import csv, netCDF4 as nc
rows = list(csv.DictReader(open("/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv")))
lev = float([r for r in rows if r["level_res"]][-1]["level_res"])
P = dict(LkMxE=86.0, WeirE=85.0, OrificeE=70.4, LkArea=225.0, OrificeA=25.0, OrificeC=0.6, WeirL=500.0, WeirC=0.4)
d = nc.Dataset("DOMAIN/LAKEPARM.nc", "a")
for k, v in P.items():
    d[k][:] = v
if "ifd" in d.variables:
    d["ifd"][:] = (lev - P["OrificeE"]) / (P["LkMxE"] - P["OrificeE"])
print("latest level", lev, {k: d[k][:].tolist() for k in d.variables if k not in ("crs",)})
d.close()
