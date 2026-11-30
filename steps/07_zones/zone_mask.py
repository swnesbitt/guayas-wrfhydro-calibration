"""Zone between the Daule-Peripa dam and La Capilla on the full_pd domain, by D8 flow tracing on the 250 m routing grid.
(v2, 2026-11-29: v1 matched GW basin indices against link IDs, which are unrelated small integers, and scattered the zone.)
  rt   (1392x960, Fulldom orientation): cells draining to La Capilla's channel cell, minus the reservoir catchment
        (calib/subdomain/catchment_mask_full250.npy, same orientation; checked to contain the lake cells)
  lsm  (116x80, LSM orientation = Fulldom flipped N-S, 12x12 blocks): block share of rt >= 0.5
  gw   (GWBUCKPARM rows): buckets whose GWBASINS cells are mostly in lsm
  links (Route_Link rows): reaches whose LINKID cells are mostly in rt
    PYTHONNOUSERSITE=1 py3 -I zone_mask.py DOMAIN   -> calib3/zone.npz
"""
import sys, collections, numpy as np, netCDF4 as nc
D = sys.argv[1]; OUT = "/data/elnino-ec/a/snesbitt/wrfhydro/calib3/zone.npz"
F = nc.Dataset(f"{D}/Fulldom_hires.nc")
fd = np.asarray(F["FLOWDIRECTION"][:]).astype(int); acc = np.asarray(F["FLOWACC"][:]); lid = np.asarray(F["LINKID"][:])
ny, nx = fd.shape
link = np.asarray(nc.Dataset(f"{D}/Route_Link.nc")["link"][:])
# ESRI D8; Fulldom rows run north->south (row index increases southward) -- verified below via flow to the outlet
step = {1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1), 64: (-1, 0), 128: (-1, 1)}
lat = np.asarray(F["LATITUDE"][:])
if lat[0, 0] < lat[-1, 0]:                       # rows south->north: flip the row step
    step = {k: (-dy, dx) for k, (dy, dx) in step.items()}
down = np.full(ny * nx, -1, np.int64)
for k, (dy, dx) in step.items():
    ii, jj = np.nonzero(fd == k); i2, j2 = ii + dy, jj + dx; ok = (i2 >= 0) & (i2 < ny) & (j2 >= 0) & (j2 < nx)
    down[ii[ok] * nx + jj[ok]] = i2[ok] * nx + j2[ok]
up = collections.defaultdict(list)
src = np.nonzero(down >= 0)[0]
order = np.argsort(down[src]); ds = down[src][order]; ss = src[order]
starts = np.searchsorted(ds, np.arange(ny * nx)); ends = np.searchsorted(ds, np.arange(ny * nx), side="right")
def upstream(cell):
    m = np.zeros(ny * nx, bool); st = [cell]; m[cell] = True
    while st:
        c = st.pop()
        for u in ss[starts[c]:ends[c]]:
            if not m[u]: m[u] = True; st.append(u)
    return m.reshape(ny, nx)
cap = np.nonzero(lid == link[1520]); k = np.argmax(acc[cap]); outlet = cap[0][k] * nx + cap[1][k]
U = upstream(outlet)
res = np.load("/data/elnino-ec/a/snesbitt/wrfhydro/calib/subdomain/catchment_mask_full250.npy")
lake = np.isin(lid, link[np.asarray(nc.Dataset(f"{D}/Route_Link.nc")["NHDWaterbodyComID"][:]) > 0])
print("La Capilla basin km2 %.0f  reservoir km2 %.0f  reservoir inside basin %.3f  lake cells in reservoir mask %.2f"
      % (U.sum() * 0.0625, res.sum() * 0.0625, (U & res).sum() / max(res.sum(), 1), (lake & res).sum() / max(lake.sum(), 1)))
rt = U & ~res
agg = ny // 116
blk = rt.reshape(116, agg, 80, agg).mean((1, 3))[::-1]          # LSM orientation (S->N)
lsm = blk >= 0.5
B = np.asarray(nc.Dataset(f"{D}/GWBASINS.nc")["BASIN"][:])      # already in LSM orientation
G = nc.Dataset(f"{D}/GWBUCKPARM.nc"); bas = np.asarray(G["Basin"][:])
gw = np.array([(B == b).any() and lsm[B == b].mean() >= 0.5 for b in bas])
nl = len(link); links = []
lid_f = lid.ravel(); rt_f = rt.ravel(); valid = lid_f > 0
s = collections.defaultdict(lambda: [0, 0])
for v, inz in zip(lid_f[valid], rt_f[valid]):
    s[v][0] += 1; s[v][1] += inz
pos = {v: i for i, v in enumerate(link)}
links = sorted(pos[v] for v, (n, z) in s.items() if z / n >= 0.5 and v in pos)
ys, xs = np.nonzero(rt)
print("zone km2 %.0f  rows %d..%d cols %d..%d  lsm cells %d  gw buckets %d  links %d" % (rt.sum() * 0.0625, ys.min(), ys.max(), xs.min(), xs.max(), lsm.sum(), gw.sum(), len(links)))
np.savez(OUT, links=np.array(links), lsm=lsm, rt=rt, gw=gw, basin=U)
