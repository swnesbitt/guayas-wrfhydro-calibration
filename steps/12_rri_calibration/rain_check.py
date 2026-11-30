"""calib6 sanity: basin-mean rain, Deffi's RRI rain file vs the calib6 LDASIN RAINRATE, over the Guayas basin polygon
(her guayas_basin.shp).  Her 0.1 deg cells: exact fractional overlap with the polygon (area-weighted); model 3 km cells:
cell-center in polygon (cells are ~1/1000 of the basin).  Both summed over the same hours (hour-ending stamps).
    python rain_check.py START END RAINFILE[,..]     e.g. 2002010101 2002060100   -> printed + rain_check_<tag>.json"""
import sys, glob, json, os
import numpy as np, pandas as pd, netCDF4 as nc, shapefile
from shapely.geometry import shape, box, Point
from shapely.ops import unary_union
from shapely.prepared import prep
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rri_forcing as RF
E = "/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test"
F = "/data/elnino-ec/a/snesbitt/wrfhydro/forcing/rri2002_2003"
t0, t1 = pd.Timestamp(sys.argv[1][:8] + "T" + sys.argv[1][8:]), pd.Timestamp(sys.argv[2][:8] + "T" + sys.argv[2][8:])
poly = unary_union([shape(s.__geo_interface__) for s in shapefile.Reader(f"{E}/guayas_basin.shp").shapes()])
W = np.zeros((RF.NY, RF.NX))
for i in range(RF.NY):
    for j in range(RF.NX):
        c = box(RF.LON[j] - RF.DX / 2, RF.LAT[i] - RF.DY / 2, RF.LON[j] + RF.DX / 2, RF.LAT[i] + RF.DY / 2)
        W[i, j] = c.intersection(poly).area / c.area * np.cos(np.radians(RF.LAT[i]))
rain = {}
for f in sys.argv[3].split(","): rain.update(RF.read_rri_rain(f))
hrs = pd.date_range(t0, t1, freq="h")
her = sum(rain[t] for t in hrs if t in rain); miss_her = sum(t not in rain for t in hrs)
her_mean = float((her * W).sum() / W.sum())
g = nc.Dataset("/data/elnino-ec/a/snesbitt/wrfhydro/domain/geo_em.guayas.nc")
la, lo = np.asarray(g["XLAT_M"][0]), np.asarray(g["XLONG_M"][0]); pp = prep(poly)
M = np.array([[pp.contains(Point(lo[a, b], la[a, b])) for b in range(la.shape[1])] for a in range(la.shape[0])])
tot = None; miss = 0
for t in hrs:
    p = f"{F}/{t:%Y%m%d%H}.LDASIN_DOMAIN1"
    if not os.path.exists(p): miss += 1; continue
    r = np.asarray(nc.Dataset(p)["RAINRATE"][0]) * 3600.0
    tot = r if tot is None else tot + r
mod_mean = float(tot[M].mean())
out = dict(period=[str(t0), str(t1)], hours=len(hrs), basin_km2_poly=round(poly.area * 111.32 ** 2 * np.cos(np.radians(-1.8)), 0),
           her_file_basin_mean_mm=round(her_mean, 1), ldasin_basin_mean_mm=round(mod_mean, 1),
           ratio=round(mod_mean / her_mean, 4), her_missing_hours=miss_her, ldasin_missing_hours=miss, model_cells=int(M.sum()))
print(json.dumps(out)); json.dump(out, open(f"rain_check_{sys.argv[1][:6]}_{sys.argv[2][:6]}.json", "w"), indent=1)
