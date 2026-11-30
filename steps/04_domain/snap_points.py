"""Snap the WRF-RRI Hydro forecast points (forecast_points_rri.csv) onto WRF-Hydro channel cells of DOMAIN/Fulldom_hires.nc:
the channel cell within SNAP_KM whose drainage area is closest (log ratio) to RRI's (largest acc in the 5 x 5 RRI cells
around the point); ties broken by distance.  -> forecast_points.csv (input to Build_Routing_Stack.py)."""
import csv, numpy as np, netCDF4 as nc
SNAP_KM = 1.5
T = "/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/topo_500m"
with open(f"{T}/acc.txt") as fh:
    h = {}
    for _ in range(6): k, v = fh.readline().split(); h[k.lower()] = float(v)
    acc = np.loadtxt(fh)
x0, y0, cs, nr = h["xllcorner"], h["yllcorner"], h["cellsize"], int(h["nrows"])
cell_r = (cs * 111.32) ** 2 * np.cos(np.radians(-1.3))
d = nc.Dataset("DOMAIN/Fulldom_hires.nc")
la, lo = np.asarray(d["LATITUDE"][:]), np.asarray(d["LONGITUDE"][:]); fa = np.asarray(d["FLOWACC"][:], float) * 0.0625
ch = np.asarray(d["CHANNELGRID"][:]) >= 0
rows = list(csv.DictReader(open("forecast_points_rri.csv")))
with open("forecast_points.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["FID", "LAT", "LON", "NAME", "RRI_KM2", "WRFH_KM2", "MOVED_M"])
    for p in rows:
        y, x = float(p["LAT"]), float(p["LON"])
        r = int((y0 + nr * cs - y) / cs); c = int((x - x0) / cs)
        tgt = acc[max(r-2,0):r+3, max(c-2,0):c+3].max() * cell_r
        dist = np.hypot((la - y) * 111.32, (lo - x) * 111.32)
        m = ch & (dist <= SNAP_KM) & (fa > 0)
        if tgt < 50:          # no RRI river near the point (Duran: east bank of the estuary): take the main stem within 2.5 km
            m = ch & (dist <= 2.5) & (fa > 0)
            score = np.where(m, -fa, np.inf)
        else:
            score = np.where(m, np.abs(np.log(np.maximum(fa, 1e-3) / max(tgt, 1e-3))) + dist / 100.0, np.inf)
        j, i = np.unravel_index(np.argmin(score), score.shape)
        print(f"{p['NAME']:18s} RRI {tgt:7.0f}  WRF-Hydro {fa[j,i]:7.0f} km2  moved {dist[j,i]*1000:5.0f} m")
        w.writerow([p["FID"], round(float(la[j, i]), 5), round(float(lo[j, i]), 5), p["NAME"], round(tgt), round(fa[j, i]), round(dist[j, i] * 1000)])
