"""Plan the WRF-Hydro domain: whole Guayas province + every basin draining into or through it.

1. GMTED2010 30" (WPS_GEOG) over a wide box, priority-flood filled, D8 flow directions.
2. Contributing area = every land cell whose D8 path reaches the province (incl. the province itself).
3. Domain = the smallest block of WRF d02 cells (3 km, Mercator) covering province + contributing area + margin,
   so wrfout_d02 fields map onto the WRF-Hydro land grid cell for cell.
4. Map for approval: hillshade, province/cantons, Guayas basin, contributing area, proposed domain, RRI domain.

    python plan_domain.py   (py3 env)  -> domain_plan.png, domain_plan.json
"""
import heapq, json, os
import numpy as np
import netCDF4 as nc
from shapely.geometry import shape, Point
from shapely.prepared import prep
from matplotlib.path import Path as MPath

OUT = os.path.dirname(os.path.abspath(__file__))
GEOG = "/data/accp/a/snesbitt/WPS_GEOG/topo_gmted2010_30s"
GEO = json.load(open("/data/elnino-ec/a/snesbitt/tablero_guayas/data/static/geo.json"))
D02 = "/data/elnino-ec/a/snesbitt/wrf_ec2/domains/fast_test/geo_em.d02.nc"
LAT0, LAT1, LON0, LON1 = -4.6, 1.4, -81.6, -77.6        # search box, wider than any basin could reach
DX = 1 / 120
MARGIN = 3                                             # d02 cells of margin around the needed area

# ---------------- GMTED mosaic ----------------
def gmted(lat0, lat1, lon0, lon1):
    x0 = int(np.floor(((lon0 % 360) - 0.004166667) / DX)) + 1
    x1 = int(np.ceil(((lon1 % 360) - 0.004166667) / DX)) + 1
    y0 = int(np.floor((lat0 + 89.99583) / DX)) + 1
    y1 = int(np.ceil((lat1 + 89.99583) / DX)) + 1
    Z = np.zeros((y1 - y0 + 1, x1 - x0 + 1), np.float32)
    for ty in range((y0 - 1) // 1200, (y1 - 1) // 1200 + 1):
        for tx in range((x0 - 1) // 1200, (x1 - 1) // 1200 + 1):
            fn = f"{GEOG}/{tx*1200+1:05d}-{tx*1200+1200:05d}.{ty*1200+1:05d}-{ty*1200+1200:05d}"
            a = np.fromfile(fn, ">i2").reshape(1206, 1206)[3:-3, 3:-3].astype(np.float32)
            gy, gx = np.arange(ty * 1200 + 1, ty * 1200 + 1201), np.arange(tx * 1200 + 1, tx * 1200 + 1201)
            sy, sx = (gy >= y0) & (gy <= y1), (gx >= x0) & (gx <= x1)
            Z[gy[sy][0] - y0:gy[sy][-1] - y0 + 1, gx[sx][0] - x0:gx[sx][-1] - x0 + 1] = a[np.ix_(sy, sx)]
    lat = -89.99583 + (np.arange(y0, y1 + 1) - 1) * DX
    lon = 0.004166667 + (np.arange(x0, x1 + 1) - 1) * DX
    lon = np.where(lon > 180, lon - 360, lon)
    return Z, lat, lon                                  # row 0 = south

Z, lat, lon = gmted(LAT0, LAT1, LON0, LON1)
ny, nx = Z.shape
LO, LA = np.meshgrid(lon, lat)
sea = Z <= 0

# ---------------- priority-flood fill (+epsilon) and D8 ----------------
filled = Z.copy().astype(np.float64)
done = np.zeros(Z.shape, bool)
pq = []
edge = np.zeros(Z.shape, bool); edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
for j, i in zip(*np.where(edge | sea)):
    heapq.heappush(pq, (filled[j, i], j, i)); done[j, i] = True
NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
while pq:
    h, j, i = heapq.heappop(pq)
    for dj, di in NB:
        y, x = j + dj, i + di
        if 0 <= y < ny and 0 <= x < nx and not done[y, x]:
            done[y, x] = True
            filled[y, x] = max(filled[y, x], h + 1e-3)
            heapq.heappush(pq, (filled[y, x], y, x))
# D8 to steepest descent (distance-weighted)
coslat = np.cos(np.radians(LA))
best = np.full(Z.shape, -1, np.int8); bslope = np.zeros(Z.shape)
for k, (dj, di) in enumerate(NB):
    sh = np.full(Z.shape, np.inf)
    ys, yd = (slice(max(dj, 0), ny + min(dj, 0)), slice(max(-dj, 0), ny + min(-dj, 0)))
    xs, xd = (slice(max(di, 0), nx + min(di, 0)), slice(max(-di, 0), nx + min(-di, 0)))
    sh[yd, xd] = filled[ys, xs]
    dist = np.hypot(dj, di * coslat)
    s = (filled - sh) / dist
    m = s > bslope
    best[m] = k; bslope[m] = s[m]

# ---------------- province mask and contributing area ----------------
prov = shape(GEO["province"]["geometry"])
pp = prep(prov)
inprov = np.zeros(Z.shape, bool)
minx, miny, maxx, maxy = prov.bounds
jj = np.where((lat >= miny - .01) & (lat <= maxy + .01))[0]; ii = np.where((lon >= minx - .01) & (lon <= maxx + .01))[0]
for j in jj:
    for i in ii:
        inprov[j, i] = pp.contains(Point(lon[i], lat[j]))
state = np.where(inprov, 1, 0).astype(np.int8)        # 1 reaches province, -1 does not, 0 unknown
state[sea & ~inprov] = -1
for j0 in range(ny):
    for i0 in range(nx):
        if state[j0, i0]:
            continue
        path = []; j, i = j0, i0
        while True:
            if state[j, i]:
                v = state[j, i]; break
            path.append((j, i))
            k = best[j, i]
            if k < 0:
                v = -1; break
            j, i = j + NB[k][0], i + NB[k][1]
            if not (0 <= j < ny and 0 <= i < nx):
                v = -1; break
        for p in path:
            state[p] = v
need = state == 1
print(f"contributing area incl. province: {need.sum() * (DX * 111.2) ** 2 * np.cos(np.radians(-2)):.0f} km2 (GMTED cells)")
edge_hit = need[0, :].any() or need[-1, :].any() or need[:, 0].any() or need[:, -1].any()
print("contributing area touches the search box edge:", edge_hit)

# ---------------- domain as a block of d02 cells ----------------
g = nc.Dataset(D02)
XL, XA = g["XLONG_M"][0].data, g["XLAT_M"][0].data
XLC, XAC = g["XLONG_C"][0].data, g["XLAT_C"][0].data       # corners (ny+1, nx+1)
nlat, nlon = LA[need], LO[need]
# d02 is Mercator: rows follow latitude, columns follow longitude
rows = np.where((XAC[1:, 0] >= nlat.min()) & (XAC[:-1, 0] <= nlat.max()))[0]
cols = np.where((XLC[0, 1:] >= nlon.min()) & (XLC[0, :-1] <= nlon.max()))[0]
r0, r1 = max(rows.min() - MARGIN, 0), min(rows.max() + MARGIN, XA.shape[0] - 1)
c0, c1 = max(cols.min() - MARGIN, 0), min(cols.max() + MARGIN, XA.shape[1] - 1)
dom = dict(d02_rows=[int(r0), int(r1)], d02_cols=[int(c0), int(c1)], ny=int(r1 - r0 + 1), nx=int(c1 - c0 + 1),
           lat=[float(XAC[r0, c0]), float(XAC[r1 + 1, c0])], lon=[float(XLC[r0, c0]), float(XLC[r0, c1 + 1])],
           contributing_km2=round(float(need.sum() * (DX * 111.2) ** 2 * np.cos(np.radians(-2)))),
           edge_hit=bool(edge_hit))
for agg, res in ((10, 300), (12, 250), (15, 200)):
    dom[f"routing_{res}m_cells"] = dom["ny"] * agg * dom["nx"] * agg
print(json.dumps(dom, indent=1))
json.dump(dom, open(f"{OUT}/domain_plan.json", "w"), indent=1)
np.savez_compressed(f"{OUT}/contrib_gmted.npz", need=need, lat=lat, lon=lon)

# ---------------- map ----------------
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
from matplotlib.patches import Rectangle

fig, ax = plt.subplots(figsize=(9.5, 11), dpi=150)
ls = LightSource(azdeg=315, altdeg=40)
zl = np.where(sea, np.nan, Z)
ext = [lon[0] - DX / 2, lon[-1] + DX / 2, lat[0] - DX / 2, lat[-1] + DX / 2]
hs = ls.hillshade(np.nan_to_num(Z, nan=0), vert_exag=0.02, dx=900, dy=900)
ax.imshow(np.where(sea, 1.0, hs), origin="lower", extent=ext, cmap="gray", vmin=0, vmax=1.3)
land = matplotlib.colors.LinearSegmentedColormap.from_list("land", ["#e9efd9", "#d8d2b0", "#b9a27e", "#8c7a68", "#ffffff"])
ax.imshow(np.ma.masked_invalid(zl), origin="lower", extent=ext, cmap=land, vmin=0, vmax=5500, alpha=.75)
ax.imshow(np.ma.masked_where(~sea, np.ones(Z.shape)), origin="lower", extent=ext,
          cmap=matplotlib.colors.ListedColormap(["#bcd6ea"]))
ax.contourf(lon, lat, need.astype(float), levels=[.5, 1.5], colors=["#2f7fd0"], alpha=.28)
ax.contour(lon, lat, need.astype(float), levels=[.5], colors=["#174a8b"], linewidths=1.8)

def draw(geom, **kw):
    gs = getattr(geom, "geoms", [geom])
    for p in gs:
        x, y = p.exterior.xy; ax.plot(x, y, **kw)

for c in GEO["cantons"]["features"] if "features" in GEO["cantons"] else []:
    draw(shape(c["geometry"]), color="#555", lw=.35, alpha=.7)
draw(prov, color="#c0392b", lw=2.2)
draw(shape(GEO["basin"]["geometry"]), color="#0b6623", lw=1.6, ls="--")
# proposed WRF-Hydro domain (d02 cell block)
ax.add_patch(Rectangle((dom["lon"][0], dom["lat"][0]), dom["lon"][1] - dom["lon"][0], dom["lat"][1] - dom["lat"][0],
                       fill=False, ec="#e67e22", lw=2.6))
# RRI domain (528 rows x 1/240 deg from X0, Y0 is the north edge)
rx0, ry1, cs, rny = -80.595, -2.436666667, 1 / 240, 528
try:
    import re
    txt = open("/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/topo_500m/dem.txt").read(400)
    hdr = dict(re.findall(r"(\w+)\s+(-?[\d.]+)", txt))
    rnx, rny = int(hdr["ncols"]), int(hdr["nrows"]); rx0, ry0, cs = float(hdr["xllcorner"]), float(hdr["yllcorner"]), float(hdr["cellsize"])
    ax.add_patch(Rectangle((rx0, ry0), rnx * cs, rny * cs, fill=False, ec="#8e44ad", lw=1.3, ls=":"))
    rri_lbl = True
except Exception:
    rri_lbl = False
ax.set_xlim(-81.2, -78.0); ax.set_ylim(-3.7, 0.4)
ax.text(-79.55, -2.95, "south of the current\nRRI domain", fontsize=8, color="#174a8b", ha="center")
ax.set_aspect(1 / np.cos(np.radians(-1.5)))
ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude")
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
h = [Line2D([], [], color="#c0392b", lw=2.2, label="Guayas province"),
     Patch(fc="#2f7fd0", alpha=.35, ec="#174a8b", label=f"Drains into/through the province ({dom['contributing_km2']:,} km²)"),
     Line2D([], [], color="#0b6623", lw=1.6, ls="--", label="Guayas River basin"),
     Line2D([], [], color="#e67e22", lw=2.6, label=f"Proposed WRF-Hydro domain: {dom['nx']} x {dom['ny']} WRF 3 km cells")]
if rri_lbl:
    h.append(Line2D([], [], color="#8e44ad", lw=1.3, ls=":", label="Current WRF-RRI Hydro domain"))
ax.legend(handles=h, loc="lower left", fontsize=8.5, framealpha=.92)
ax.set_title("WRF-Hydro domain for approval\nprovince + every basin that drains into or through it (GMTED 30\" D8)",
             fontsize=11)
fig.tight_layout()
fig.savefig(f"{OUT}/domain_plan.png")
print("wrote", f"{OUT}/domain_plan.png")
