"""calib5 stage-1 zone: the catchment draining to the Daule-Peripa reservoir ("upper Daule", Deffi's upstream model).
D8 tracing on the 250 m routing grid (Fulldom FLOWDIRECTION, ESRI codes, same code as calib3/zone_mask.py):
  rt    (Fulldom orientation): every cell whose D8 path reaches a Daule-Peripa lake cell (LINKID of a Route_Link
        reach with NHDWaterbodyComID == 1; LAKEGRID is empty, lakes are reach-based), lake cells included.  Cross-checked against calib/subdomain/catchment_mask_full250.npy (the reservoir
        catchment the calib2 sub-domain was cut from).
  lsm   (116x80, LSM orientation = Fulldom flipped N-S, 12x12 blocks): block share of rt >= 0.5
  gw    (GWBUCKPARM rows): buckets whose GWBASINS cells are mostly in lsm
  links (Route_Link rows): reaches whose LINKID cells are mostly in rt (lake reaches included; n is unused there)
    PYTHONNOUSERSITE=1 py3 -I zone_upper.py [DOMAIN=domain/DOMAIN]   -> calib5/zone_upper.npz
"""
import sys, collections, json, numpy as np, netCDF4 as nc
W = "/data/elnino-ec/a/snesbitt/wrfhydro"
D = sys.argv[1] if len(sys.argv) > 1 else f"{W}/domain/DOMAIN"; OUT = f"{W}/calib5/zone_upper.npz"
F = nc.Dataset(f"{D}/Fulldom_hires.nc")
fd = np.asarray(F["FLOWDIRECTION"][:]).astype(int); lid = np.asarray(F["LINKID"][:])
ny, nx = fd.shape
step = {1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1), 64: (-1, 0), 128: (-1, 1)}
lat = np.asarray(F["LATITUDE"][:])
if lat[0, 0] < lat[-1, 0]: step = {k: (-dy, dx) for k, (dy, dx) in step.items()}
down = np.full(ny * nx, -1, np.int64)
for k, (dy, dx) in step.items():
    ii, jj = np.nonzero(fd == k); i2, j2 = ii + dy, jj + dx; ok = (i2 >= 0) & (i2 < ny) & (j2 >= 0) & (j2 < nx)
    down[ii[ok] * nx + jj[ok]] = i2[ok] * nx + j2[ok]
src = np.nonzero(down >= 0)[0]; order = np.argsort(down[src]); ds = down[src][order]; ss = src[order]
starts = np.searchsorted(ds, np.arange(ny * nx)); ends = np.searchsorted(ds, np.arange(ny * nx), side="right")
R = nc.Dataset(f"{D}/Route_Link.nc")
lake = np.isin(lid, np.asarray(R["link"][:])[np.asarray(R["NHDWaterbodyComID"][:]) == 1])   # reach-based lake: its 13 reaches
m = lake.ravel().copy(); st = list(np.nonzero(m)[0])
while st:
    c = st.pop()
    for u in ss[starts[c]:ends[c]]:
        if not m[u]: m[u] = True; st.append(u)
rt = m.reshape(ny, nx)
old = np.load(f"{W}/calib/subdomain/catchment_mask_full250.npy").astype(bool)
c3 = np.load(f"{W}/calib3/zone.npz")["rt"]
chk = dict(lake_cells=int(lake.sum()), upper_km2=round(rt.sum() * 0.0625, 1), calib_mask_km2=round(old.sum() * 0.0625, 1),
           overlap_of_upper_in_calib_mask=round(float((rt & old).sum() / rt.sum()), 4),
           overlap_of_calib_mask_in_upper=round(float((rt & old).sum() / old.sum()), 4),
           cells_shared_with_calib3_lower_zone=int((rt & c3).sum()))
agg = ny // 116
lsm = rt.reshape(116, agg, 80, agg).mean((1, 3))[::-1] >= 0.5
B = np.asarray(nc.Dataset(f"{D}/GWBASINS.nc")["BASIN"][:])
bas = np.asarray(nc.Dataset(f"{D}/GWBUCKPARM.nc")["Basin"][:])
gw = np.array([(B == b).any() and lsm[B == b].mean() >= 0.5 for b in bas])
link = np.asarray(nc.Dataset(f"{D}/Route_Link.nc")["link"][:]); pos = {v: i for i, v in enumerate(link)}
s = collections.defaultdict(lambda: [0, 0]); lf = lid.ravel(); rf = rt.ravel(); ok = lf > 0
for v, z in zip(lf[ok], rf[ok]): s[v][0] += 1; s[v][1] += z
links = np.array(sorted(pos[v] for v, (n, z) in s.items() if z / n >= 0.5 and v in pos))
chk.update(lsm_cells=int(lsm.sum()), lsm_km2=round(lsm.sum() * 9.0, 0), gw_buckets=int(gw.sum()), links=int(len(links)),
           dam_link_439_in_zone=bool(439 in set(links.tolist())))
print(json.dumps(chk, indent=1)); json.dump(chk, open(OUT.replace(".npz", ".json"), "w"), indent=1)
np.savez(OUT, links=links, lsm=lsm, rt=rt, gw=gw)
