"""Map of the final WRF-Hydro routing domain (DOMAIN/Fulldom_hires.nc, pass 3): basins by outlet (D8 FLOWDIRECTION,
pointer jumping), the channel network by stream order, ocean masked, province / Guayas basin / RRI domain, forecast
points and Daule-Peripa.   python map_basins.py  (py3 env) -> basins_final.png"""
import csv, json
import numpy as np, netCDF4 as nc, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from shapely.geometry import shape

d = nc.Dataset("DOMAIN/Fulldom_hires.nc")
fd = np.asarray(d["FLOWDIRECTION"][:]).astype(int)
z = np.asarray(d["TOPOGRAPHY"][:], float)
ch = np.asarray(d["CHANNELGRID"][:]) >= 0
so = np.asarray(d["STREAMORDER"][:], float)
la, lo = np.asarray(d["LATITUDE"][:]), np.asarray(d["LONGITUDE"][:])
ny, nx = fd.shape
sea = (z < -9000) | ~np.isfinite(z)
# ESRI D8 on a north-up array (row 0 = north): 1 E, 2 SE, 4 S, 8 SW, 16 W, 32 NW, 64 N, 128 NE
step = {1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1), 64: (-1, 0), 128: (-1, 1)}
idx = np.arange(ny * nx).reshape(ny, nx)
nxt = idx.copy()
for code, (dj, di) in step.items():
    jj, ii = np.where(fd == code)
    j2, i2 = jj + dj, ii + di
    ok = (j2 >= 0) & (j2 < ny) & (i2 >= 0) & (i2 < nx)
    ok[ok] &= ~sea[j2[ok], i2[ok]]                     # flowing into the sea: this cell is the outlet
    nxt[jj[ok], ii[ok]] = idx[j2[ok], i2[ok]]
nxt = nxt.ravel()
for _ in range(25):                                    # pointer jumping: 2^25 >> any path length
    nxt = nxt[nxt]
out = nxt.reshape(ny, nx)
out[sea] = -1
ids, cnt = np.unique(out[out >= 0], return_counts=True)
area = cnt * 0.0625
order = np.argsort(-area)
top = ids[order[:14]]
lab = np.full(out.shape, -1)
for k, o in enumerate(top):
    lab[out == o] = k
lab[(out >= 0) & (lab < 0)] = len(top)                 # small coastal catchments
print("domain land", round(area.sum()), "km2; basins (outlets):", len(ids))
for k, o in enumerate(top):
    j, i = divmod(int(o), nx)
    print(f"  {k+1:2d} {area[order[k]]:9.0f} km2  outlet {la[j, i]:.3f}, {lo[j, i]:.3f}")
print(f"  others: {area[order[14:]].sum():.0f} km2 in {len(ids) - 14} small coastal catchments")

geo = json.load(open("/data/elnino-ec/a/snesbitt/tablero_guayas/data/static/geo.json"))
cols = ["#8dd3c7", "#ffffb3", "#bebada", "#fb8072", "#80b1d3", "#fdb462", "#b3de69", "#fccde5", "#bc80bd",
        "#ccebc5", "#ffed6f", "#a6cee3", "#b2df8a", "#cab2d6", "#e8e8e8"]
fig, ax = plt.subplots(figsize=(10, 12), dpi=150)
ax.pcolormesh(lo, la, np.ma.masked_where(~sea, np.ones_like(z)), cmap=ListedColormap(["#bcd6ea"]), shading="auto")
ax.pcolormesh(lo, la, np.ma.masked_less(lab, 0), cmap=ListedColormap(cols), vmin=-.5, vmax=len(cols) - .5, shading="auto", alpha=.85)
s = np.ma.masked_where(~ch | (so < 3), so)
ax.pcolormesh(lo, la, s, cmap=ListedColormap(["#6baed6", "#4292c6", "#2171b5", "#08519c"]), vmin=2.5, vmax=6.5, shading="auto")
def draw(g, **kw):
    for p in getattr(g, "geoms", [g]):
        x, y = p.exterior.xy; ax.plot(x, y, **kw)
draw(shape(geo["province"]["geometry"]), color="#c0392b", lw=1.8)
draw(shape(geo["basin"]["geometry"]), color="#0b6623", lw=1.2, ls="--")
ax.axhline(-2.4367, xmin=0, xmax=1, color="#8e44ad", ls=":", lw=1.2)
ax.text(-80.66, -2.42, "south edge of the WRF-RRI Hydro domain", fontsize=7, color="#8e44ad")
for p in csv.DictReader(open("forecast_points.csv")):
    ax.plot(float(p["LON"]), float(p["LAT"]), "k^", ms=5)
# Daule-Peripa: the mapped outline (lakes.geojson, Copernicus water body mask) and its outlet reach (RouteLink)
lake = shape(json.load(open("lakes.geojson"))["features"][0]["geometry"])
for p in getattr(lake, "geoms", [lake]):
    x, y = p.exterior.xy
    ax.fill(x, y, fc="#08306b", ec="#08306b", lw=.8, zorder=5)
rl = nc.Dataset("DOMAIN/Route_Link.nc"); wbid = np.asarray(rl["NHDWaterbodyComID"][:]); lnk = np.asarray(rl["link"][:]); tov = np.asarray(rl["to"][:]); inl = set(lnk[wbid > 0].tolist())
for i in np.where(wbid > 0)[0]:
    if int(tov[i]) not in inl:
        ax.plot(float(rl["lon"][i]), float(rl["lat"][i]), "o", mfc="white", mec="#08306b", ms=6, zorder=6)
ax.annotate("Daule-Peripa reservoir\nlevel pool: 70.4-86 m, 225 km2 effective\n(CELEC 2013-2026)",
            xy=(-79.70, -0.87), xytext=(-79.55, -0.62), fontsize=7.5, color="#08306b", zorder=7,
            arrowprops=dict(arrowstyle="-", color="#08306b", lw=.8),
            bbox=dict(boxstyle="round,pad=.25", fc="white", ec="#08306b", lw=.6, alpha=.9))
for k, o in enumerate(top[:10]):
    m = lab == k
    ax.text(lo[m].mean(), la[m].mean(), f"{k+1}", fontsize=9, weight="bold", ha="center", va="center",
            bbox=dict(boxstyle="round,pad=.15", fc="white", ec="none", alpha=.8))
ax.set_aspect(1 / np.cos(np.radians(-1.7)))
ax.set_xlim(lo.min(), lo.max()); ax.set_ylim(la.min(), la.max())
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
h = [Patch(fc="#bcd6ea", label="sea (masked: Copernicus water body mask)"),
     Line2D([], [], color="#08519c", lw=2, label="channels, Strahler order >= 3 (250 m)"),
     Line2D([], [], color="#c0392b", lw=1.8, label="Guayas province"),
     Line2D([], [], color="#0b6623", lw=1.2, ls="--", label="Guayas River basin"),
     Line2D([], [], marker="^", color="k", lw=0, label="forecast points"),
     Patch(fc="#08306b", label="Daule-Peripa (mapped outline)"),
     Line2D([], [], marker="o", mfc="white", mec="#08306b", lw=0, label="reservoir outlet reach")]
ax.legend(handles=h, loc="lower left", fontsize=8, framealpha=.92)
ax.set_title("WRF-Hydro Guayas domain: basins by outlet (numbered by area) and channel network\n"
             "Copernicus GLO-30, ocean masked, WRF-RRI Hydro rivers burned in", fontsize=10)
fig.tight_layout(); fig.savefig("basins_final.png"); print("wrote basins_final.png")
