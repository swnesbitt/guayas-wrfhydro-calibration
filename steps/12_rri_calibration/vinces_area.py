"""calib6: check the frxst points used for GRDC La Capilla (3844400) and Vinces (3844450) by D8 drainage area on
Fulldom_hires (250 m).  Area = number of cells draining through the reach's channel cells x cell area."""
import numpy as np, netCDF4 as nc, zipfile, re, sys
D = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5/domains/base_dry"
Z = "/data/francina/b/deffip2/RRI_CUI/Project/Ecuador_test/RRI_v3_2002_2003/observations/GRDC_5stations.zip"
f = nc.Dataset(f"{D}/Fulldom_hires.nc")
fd = np.asarray(f["FLOWDIRECTION"][:]).astype(int); lk = np.asarray(f["LINKID"][:]) if "LINKID" in f.variables else None
x = np.asarray(f["x"][:]); y = np.asarray(f["y"][:]); dx = abs(x[1] - x[0]); ca = dx * abs(y[1] - y[0]) / 1e6
ny, nx = fd.shape
# WRF-Hydro D8 codes (ESRI): 1 E, 2 SE, 4 S, 8 SW, 16 W, 32 NW, 64 N, 128 NE; rows are south->north in Fulldom (y ascending?)
north_up = y[0] > y[-1]
dmap = {1: (0, 1), 2: (-1, 1), 4: (-1, 0), 8: (-1, -1), 16: (0, -1), 32: (1, -1), 64: (1, 0), 128: (1, 1)}
if north_up: dmap = {k: (-a, b) for k, (a, b) in dmap.items()}
to = -np.ones(ny * nx, int)
for k, (di, dj) in dmap.items():
    ii, jj = np.nonzero(fd == k); ti, tj = ii + di, jj + dj; ok = (ti >= 0) & (ti < ny) & (tj >= 0) & (tj < nx)
    to[ii[ok] * nx + jj[ok]] = ti[ok] * nx + tj[ok]
indeg = np.bincount(to[to >= 0], minlength=ny * nx); acc = np.ones(ny * nx)
q = list(np.nonzero(indeg == 0)[0])
while q:
    c = q.pop(); t = to[c]
    if t >= 0:
        acc[t] += acc[c]; indeg[t] -= 1
        if indeg[t] == 0: q.append(t)
acc = acc.reshape(ny, nx) * ca
r = nc.Dataset(f"{D}/Route_Link.nc"); link = np.asarray(r["link"][:])
for name, row, gid in (("La Capilla", 1520, "3844400"), ("Vinces", 1586, "3844450")):
    m = lk == link[row]
    head = zipfile.ZipFile(Z).read(f"{gid}_Q_Day.Cmd.txt").decode("latin-1")
    a = re.search(r"Catchment area.*?:\s*([\d.]+)", head); la = re.search(r"Latitude.*?:\s*([-\d.]+)", head); lo = re.search(r"Longitude.*?:\s*([-\d.]+)", head)
    print(f"{name}: Route_Link row {row} link {link[row]} at {float(r['lat'][row]):.4f},{float(r['lon'][row]):.4f}; "
          f"D8 area at reach outlet {acc[m].max():.0f} km2 (reach top {acc[m].min():.0f}); GRDC {gid} area {a.group(1) if a else '?'} km2 at {la.group(1) if la else '?'},{lo.group(1) if lo else '?'}")
# best drainage-area match among all reaches near Vinces
lat = np.asarray(r["lat"][:]); lon = np.asarray(r["lon"][:])
near = np.nonzero((abs(lat + 1.549167) < 0.08) & (abs(lon + 79.750556) < 0.08))[0]
for i in near:
    m = lk == link[i]
    if m.any(): print("  near Vinces: row", i, "link", link[i], f"{lat[i]:.4f},{lon[i]:.4f}", f"area {acc[m].max():.0f} km2")
