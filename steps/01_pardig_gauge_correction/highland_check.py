"""Highland check of the PARDIG gauge-scaling plateau: does PARDIG-NRT read more than x2 dry above 3000 m?

The logistic factor (../logistic_factor.json, fit_logistic_factor.py) was fit to 164 INAMHI gauges, UTC days
2026-10-06..10-25, with the upper plateau capped at hi <= 2.0.  This script re-derives the gauge/PARDIG ratios by
elevation band for every window the ec-gauges ledger can support and refits the same logistic with hi allowed to 4.0.

Gauges: ec-gauges ledger, source=inamhi, variable 017140801h (hourly precip), latest version per (station, hour),
        sentinel >= 300 mm and < 0 dropped, station screen (verif gauges.screen: wet fraction / mean rate) applied per
        window, complete UTC days only (24 hourly values; hour ending T -> day floor(T - 1 h)).
        Day-level flags after gauge_qc.py: S1 gauge >= 50 mm with PARDIG < 2 mm and every gauge within 30 km < 5 mm;
        S2 gauge 0 with PARDIG >= 25 mm and the median gauge within 30 km >= 15 mm.  (Station-year log-ratio outlier
        rule Y1 is NOT applied: it would prune exactly the high ratios under test.)
        source=inamhi_file / celec_file hold no gauge above ~200 m and are not used.
PARDIG: hourly mm (hour ending T) from pardig_2016_2025_ec.zarr and wrfhydro/calib2/pardig2026/hourly.npz, nearest
        0.1 deg cell (argmin |lat - lat_g|, |lon - lon_g|, as verif/pardig.py does), summed over the 24 hours ending
        01..24 UTC of the day; days with any missing hour dropped.  Checked against verif sat/pardig.parquet in Oct.
Fit:    f(z) = lo + (hi - lo) / (1 + exp(-(z - z0) / s)); objective as fit_logistic_factor.py (band-total matching
        sum(G) vs sum(f P) per band / sum(P), plus 1e-3 * per-gauge term), 12 starts, L-BFGS-B, 300-sample day-block
        bootstrap.  Bands: "4band" = verif PARDIG_ADJ_BANDS edges (500/1500/2500 m: everything above 2500 m is one band,
        exactly as the original fit) and "7band" = 500/1500/2500/3000/3500/4000 m (lets the data see the plateau).
    sbatch run.sh   (py3 env, PYTHONNOUSERSITE=1 -I)  -> results.json, band_tables.csv, per_gauge.csv, logistic_wet.png
"""
import json, os, sys
from math import cos, radians
from multiprocessing import Pool
import numpy as np, pandas as pd, zarr
from scipy.optimize import minimize
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, "/data/keeling/a/snesbitt/python/wrf-verif")
from verif import gauges

H = os.path.dirname(os.path.abspath(__file__))
META = "/data/accp/a/snesbitt/gauge-ec/meta/stations_current.parquet"
ZARR = "/data/elnino-ec/a/snesbitt/pardig_hist/pardig_2016_2025_ec.zarr"
NPZ = "/data/elnino-ec/a/snesbitt/wrfhydro/calib2/pardig2026/hourly.npz"
PLAT = np.arange(835, 935) / 10.0 - 90.0
PLON = np.arange(2760, 2860) / 10.0 - 360.0
BOX = (-80.7, -78.6, -3.3, -0.1)
EDGES7 = [500, 1500, 2500, 3000, 3500, 4000]
LAB7 = ["0-500", "500-1500", "1500-2500", "2500-3000", "3000-3500", "3500-4000", "4000+"]
EDGES4 = [500, 1500, 2500]
OLD = dict(lo=1.19, hi=2.0, z0=2845.0, s=229.0)
NBOOT = 300

# ------------------------------------------------------------------ gauges
meta = pd.read_parquet(META)[["station_id", "code", "name", "latitude", "longitude", "elevation"]].drop_duplicates("station_id")
obs, nsent = gauges.hourly(pd.Timestamp("2015-01-01 01:00", tz="UTC"), pd.Timestamp("2026-10-28 00:00", tz="UTC"))
obs["day"] = (obs.valid_time - pd.Timedelta(hours=1)).dt.tz_convert(None).dt.floor("D")
print(f"hourly rows {len(obs)}, sentinel dropped {nsent}", flush=True)

# windows: (name, first day, last day, min complete days per station, role)
WIN = [("JanMay%d" % y, f"{y}-01-01", f"{y}-05-31", 30, "wet") for y in range(2016, 2027)]
WIN += [("OctDec2025", "2025-10-01", "2025-12-31", 30, "other"), ("JunOct2026", "2026-06-01", "2026-10-27", 30, "other"),
        ("Sep2026", "2026-09-11", "2026-09-30", 10, "split"), ("Oct2026", "2026-10-01", "2026-10-27", 20, "split"),
        ("Oct06_25_2026", "2026-10-06", "2026-10-25", 10, "orig")]
FRAG = [("JanMay2025_frag", "2025-01-01", "2025-05-31", 5), ("JanMay2026_frag", "2026-01-01", "2026-05-31", 5)]


def complete_days(o):
    g = o.groupby(["station_id", "day"]).obs_mm.agg(["sum", "size"]).reset_index()
    return g[g["size"] >= 24].rename(columns={"sum": "gauge"})[["station_id", "day", "gauge"]]


# ------------------------------------------------------------------ PARDIG at gauge cells
st = meta[meta.station_id.isin(obs.station_id.unique())].copy()
st = st[st.latitude.between(PLAT[0] - .05, PLAT[-1] + .05) & st.longitude.between(PLON[0] - .05, PLON[-1] + .05)]
st = st[np.isfinite(st.elevation)].reset_index(drop=True)
st["iy"] = np.abs(PLAT[None, :] - st.latitude.values[:, None]).argmin(1)
st["ix"] = np.abs(PLON[None, :] - st.longitude.values[:, None]).argmin(1)
st["cell"] = st.iy * 1000 + st.ix
st["box"] = st.longitude.between(BOX[0], BOX[1]) & st.latitude.between(BOX[2], BOX[3])
st["band"] = pd.cut(st.elevation, [-1e9] + EDGES7 + [1e9], labels=LAB7, right=True)
obs = obs[obs.station_id.isin(st.station_id)]
cd_all = complete_days(obs)
need_days = pd.DatetimeIndex(sorted(cd_all.day.unique()))
print(f"stations in PARDIG grid {len(st)}; complete gauge-days {len(cd_all)} on {len(need_days)} days", flush=True)

g = zarr.open_group(ZARR, mode="r"); ht = pd.to_datetime(np.asarray(g["time"][:]), unit="s")
z = np.load(NPZ); t2 = pd.to_datetime(z["times"]); p2 = z["precip_mmh"]
iy, ix = st.iy.values, st.ix.values
frames = []
for mo in sorted(set(need_days.to_period("M"))):
    a = mo.start_time + pd.Timedelta(hours=1); b = mo.end_time.floor("D") + pd.Timedelta(days=1)
    if b <= ht.max():
        k = np.flatnonzero((ht >= a) & (ht <= b))
        if not len(k): continue
        blk = np.asarray(g["precip_mmh"][k[0]:k[-1] + 1])[:, iy, ix]; tt = ht[k[0]:k[-1] + 1]
    else:
        k = np.flatnonzero((t2 >= a) & (t2 <= b))
        if not len(k): continue
        blk = p2[k][:, iy, ix]; tt = t2[k]
    frames.append(pd.DataFrame(blk, index=tt, columns=st.station_id.values))
ph = pd.concat(frames); ph = ph[~ph.index.duplicated()].sort_index()
full = pd.date_range(ph.index.min().floor("D") + pd.Timedelta(hours=1), ph.index.max(), freq="h")
ph = ph.reindex(full)
lab = (ph.index - pd.Timedelta(hours=1)).floor("D")
cnt = ph.notna().groupby(lab).sum(); pdd = ph.groupby(lab).sum(min_count=1).where(cnt >= 24)
P = pdd.stack().rename("sat_mm").reset_index(); P.columns = ["day", "station_id", "sat_mm"]

M = cd_all.merge(P, on=["station_id", "day"]).merge(st[["station_id", "elevation", "band", "box", "cell", "latitude", "longitude"]], on="station_id")
M = M.dropna(subset=["sat_mm"])

# check against verif sat/pardig.parquet (same stations, Oct 2026)
chk = {}
try:
    v = pd.read_parquet("/data/elnino-ec/a/snesbitt/wrf_verif/sat/pardig.parquet", columns=["day", "station_id", "sat_mm"])
    v["day"] = pd.to_datetime(v.day); v = v.rename(columns={"sat_mm": "verif"})
    q = M[M.day.between("2026-10-06", "2026-10-25")].merge(v, on=["station_id", "day"]).dropna()
    chk = dict(n=int(len(q)), r=round(float(np.corrcoef(q.sat_mm, q.verif)[0, 1]), 4), sum_ratio=round(float(q.sat_mm.sum() / q.verif.sum()), 4))
except Exception as e:
    chk = dict(error=str(e))
print("PARDIG check vs verif parquet:", chk, flush=True)

# day-level flags S1/S2 (neighbors within 30 km)
xy = st.set_index("station_id")[["latitude", "longitude"]]
nb = {}
for s_, r in xy.iterrows():
    dk = np.hypot((xy.latitude - r.latitude) * 111, (xy.longitude - r.longitude) * 111 * cos(radians(r.latitude)))
    nb[s_] = [o for o in xy.index[(dk <= 30) & (xy.index != s_)]]
piv = M.pivot_table(index="day", columns="station_id", values="gauge")
nmax = np.full(len(M), np.nan); nmed = np.full(len(M), np.nan)
for s_, idx in M.groupby("station_id").groups.items():
    n = [o for o in nb.get(s_, []) if o in piv.columns]
    if not n: continue
    sub = piv[n].reindex(M.loc[idx, "day"].values)
    pos = M.index.get_indexer(idx)
    nmax[pos] = sub.max(axis=1).values; nmed[pos] = sub.median(axis=1).values
M["flag"] = ""
M.loc[(M.gauge >= 50) & (M.sat_mm < 2) & (nmax < 5), "flag"] = "S1"
M.loc[(M.gauge == 0) & (M.sat_mm >= 25) & (nmed >= 15), "flag"] = "S2"
flags = M.flag.value_counts().to_dict()
print("day flags", flags, flush=True)
M = M[M.flag == ""].drop(columns="flag").reset_index(drop=True)


def window(d0, d1):
    """Complete, screened gauge-days in [d0, d1] (station screen recomputed on that window's hours)."""
    o = obs[(obs.day >= d0) & (obs.day <= d1)]
    _, rep = gauges.screen(o, None)
    bad = {r["station_id"] for r in rep["excluded"]}
    m = M[(M.day >= d0) & (M.day <= d1) & ~M.station_id.astype(str).isin(bad)]
    return m, sorted(bad)


def per_gauge(m, nmin):
    pg = m.groupby("station_id").agg(G=("gauge", "sum"), P=("sat_mm", "sum"), z=("elevation", "first"), n=("day", "size"),
                                     band=("band", "first"), box=("box", "first"), cell=("cell", "first")).reset_index()
    return pg[(pg.n >= nmin) & (pg.P > 1) & (pg.G > 0)]


def band_table(m, pg):
    rows = []
    mm = m[m.station_id.isin(pg.station_id)]
    for b in LAB7:
        q = pg[pg.band == b]; d = mm[mm.band == b]; d1 = d[d.sat_mm >= 1]
        rows.append(dict(band=b, n_gauges=int(len(q)), gauge_days=int(len(d)),
                         total_ratio=round(float(q.G.sum() / q.P.sum()), 3) if len(q) else None,
                         median_gauge_ratio=round(float((q.G / q.P).median()), 3) if len(q) else None,
                         median_P_total=round(float(q.P.median()), 1) if len(q) else None,
                         median_G_total=round(float(q.G.median()), 1) if len(q) else None,
                         ratio_P_ge_1mm=round(float(d1.gauge.sum() / d1.sat_mm.sum()), 3) if len(d1) and d1.sat_mm.sum() > 0 else None,
                         gauge_days_P_ge_1mm=int(len(d1)), n_cells=int(q.cell.nunique())))
    return rows


# ------------------------------------------------------------------ fit (as fit_logistic_factor.py)
def f(zv, th):
    lo, hi, z0, s = th
    return lo + (hi - lo) / (1 + np.exp(-(zv - z0) / s))


def fit(df, edges, bounds):
    G, Pv, zv = df.G.values, df.P.values, df.z.values
    bi = np.searchsorted(edges, zv)
    ks = np.unique(bi)
    def obj(th):
        fp = f(zv, th) * Pv
        return sum((G[bi == k].sum() - fp[bi == k].sum()) ** 2 / Pv[bi == k].sum() for k in ks) + 1e-3 * np.sum((G - fp) ** 2 / Pv)
    best = None
    for z0 in (1500, 2000, 2500, 3000):
        for s in (150, 300, 600):
            r = minimize(obj, [1.2, 1.7, z0, s], method="L-BFGS-B", bounds=bounds)
            if best is None or r.fun < best.fun:
                best = r
    return best.x


CAP = [(1.0, 1.5), (1.3, 2.0), (1000, 3500), (150, 800)]
UNCAP = [(1.0, 1.5), (1.3, 4.0), (1000, 3500), (150, 800)]


def _boot(args):
    seed, m, days, nmin, edges, bounds = args
    rng = np.random.default_rng(seed)
    ds = rng.choice(days, len(days), replace=True)
    cnt = pd.Series(ds).value_counts()
    b = m[m.day.isin(cnt.index)].copy(); w = b.day.map(cnt).values
    b["gauge"] *= w; b["sat_mm"] *= w
    pb = b.assign(nn=w).groupby("station_id").agg(G=("gauge", "sum"), P=("sat_mm", "sum"), z=("elevation", "first"), n=("nn", "sum")).reset_index()
    pb = pb[(pb.n >= nmin) & (pb.P > 1) & (pb.G > 0)]
    return fit(pb, edges, bounds)


def fit_with_boot(m, pg, nmin, edges, bounds, pool, tag):
    th = fit(pg, edges, bounds)
    days = np.array(sorted(m.day.unique()))
    mm = m[m.station_id.isin(pg.station_id)]
    boots = np.array(pool.map(_boot, [(i, mm, days, nmin, edges, bounds) for i in range(NBOOT)]))
    ci = {k: [round(float(np.percentile(boots[:, i], 5)), 3), round(float(np.percentile(boots[:, i], 95)), 3)]
          for i, k in enumerate(("lo", "hi", "z0_m", "s_m"))}
    hi_at_bound = float(np.mean(boots[:, 1] >= bounds[1][1] - 1e-3))
    out = dict(lo=round(th[0], 3), hi=round(th[1], 3), z0_m=round(th[2], 0), s_m=round(th[3], 0), ci90=ci,
               gauges=int(len(pg)), gauge_days=int(len(mm)), boot_frac_hi_at_upper_bound=round(hi_at_bound, 3),
               factor_at={int(zz): round(float(f(zz, th)), 3) for zz in (0, 1000, 2000, 2500, 3000, 3500, 4000)},
               total_ratio_check=round(float((f(pg.z.values, th) * pg.P).sum() / pg.G.sum()), 3))
    print(tag, json.dumps(out), flush=True)
    return out, th, boots


if __name__ == "__main__":
    res = dict(question="Does PARDIG-NRT underestimate rain by more than x2 above 3000 m?", pardig_check_vs_verif=chk,
               sentinel_rows_dropped=int(nsent), day_flags_dropped=flags, stations_in_pardig_grid=int(len(st)))
    # ---------------- 1. coverage inventory (all windows, Ecuador-wide and Guayas box)
    inv = []; tables = []; pgs = {}
    for name, d0, d1, nmin, role in WIN + [(a, b, c, n, "fragment") for a, b, c, n in FRAG]:
        m, bad = window(pd.Timestamp(d0), pd.Timestamp(d1))
        for reg in ("ecuador", "box"):
            mr = m[m.box] if reg == "box" else m
            pg_any = per_gauge(mr, 1); pg = per_gauge(mr, nmin)
            for b in LAB7:
                inv.append(dict(window=name, region=reg, band=b, gauges_any_complete_day=int((pg_any.band == b).sum()),
                                gauge_days=int((mr.band == b).sum()), gauges_meeting_min=int((pg.band == b).sum()), min_days=nmin))
            if len(pg):
                for r in band_table(mr, pg):
                    tables.append(dict(window=name, region=reg, min_days=nmin, **r))
            pgs[(name, reg)] = pg
        res.setdefault("screen_excluded", {})[name] = bad
    inv = pd.DataFrame(inv); tables = pd.DataFrame(tables)
    tables.to_csv(f"{H}/band_tables.csv", index=False)
    invp = inv[inv.region == "ecuador"].pivot(index="window", columns="band", values="gauges_meeting_min")[LAB7]
    print(invp.to_string(), flush=True)
    res["coverage_gauges_meeting_min_days"] = {reg: inv[inv.region == reg].pivot(index="window", columns="band", values="gauges_meeting_min")[LAB7].to_dict("index") for reg in ("ecuador", "box")}
    res["coverage_gauges_any_complete_day"] = {reg: inv[inv.region == reg].pivot(index="window", columns="band", values="gauges_any_complete_day")[LAB7].to_dict("index") for reg in ("ecuador", "box")}
    res["coverage_gauge_days"] = {reg: inv[inv.region == reg].pivot(index="window", columns="band", values="gauge_days")[LAB7].to_dict("index") for reg in ("ecuador", "box")}
    res["band_tables"] = {f"{w}|{r}": tables[(tables.window == w) & (tables.region == r)].drop(columns=["window", "region"]).to_dict("records")
                          for w, r in tables[["window", "region"]].drop_duplicates().itertuples(index=False)}
    # fragments: list the high stations
    frag = []
    for name, d0, d1, nmin in FRAG:
        pg = per_gauge(window(pd.Timestamp(d0), pd.Timestamp(d1))[0], nmin)
        q = pg[pg.z >= 2500].merge(meta[["station_id", "code", "name"]], on="station_id")
        for r in q.itertuples():
            frag.append(dict(window=name, code=r.code, name=r.name, z=r.z, days=int(r.n), G=round(r.G, 1), P=round(r.P, 1), ratio=round(r.G / r.P, 2)))
    res["wet_season_fragments_above_2500m"] = frag

    # ---------------- 3. fits
    pooled_m = M.copy()            # every complete, flagged-clean gauge-day 2016..2026-10-27
    _, bad_pool = window(pooled_m.day.min(), pooled_m.day.max())
    pooled_m = pooled_m[~pooled_m.station_id.astype(str).isin(bad_pool)]
    pg_pool = per_gauge(pooled_m, 30)
    fits = {}; curves = {}
    with Pool(int(os.environ.get("SLURM_CPUS_PER_TASK", 4))) as pool:
        m_o, _ = window(pd.Timestamp("2026-10-06"), pd.Timestamp("2026-10-25")); pg_o = per_gauge(m_o, 10)
        fits["Oct06_25_capped_4band_replication"], _, _ = fit_with_boot(m_o, pg_o, 10, EDGES4, CAP, pool, "orig-replicate")
        fits["Oct06_25_uncapped_4band"], _, _ = fit_with_boot(m_o, pg_o, 10, EDGES4, UNCAP, pool, "oct-uncap4")
        fits["Oct06_25_uncapped_7band"], th_o7, b_o7 = fit_with_boot(m_o, pg_o, 10, EDGES7, UNCAP, pool, "oct-uncap7")
        m_s, _ = window(pd.Timestamp("2026-09-11"), pd.Timestamp("2026-09-30")); pg_s = per_gauge(m_s, 10)
        fits["Sep11_30_2026_uncapped_7band"], th_s7, b_s7 = fit_with_boot(m_s, pg_s, 10, EDGES7, UNCAP, pool, "sep-uncap7")
        fits["pooled_all_uncapped_4band"], _, _ = fit_with_boot(pooled_m, pg_pool, 30, EDGES4, UNCAP, pool, "pool-uncap4")
        fits["pooled_all_uncapped_7band"], th_p7, b_p7 = fit_with_boot(pooled_m, pg_pool, 30, EDGES7, UNCAP, pool, "pool-uncap7")
        fits["pooled_all_capped_7band"], _, _ = fit_with_boot(pooled_m, pg_pool, 30, EDGES7, CAP, pool, "pool-cap7")
        # sensitivity: z0 allowed to 4500 m (the 7-band fits sit on the 3500 m bound)
        WIDE = [(1.0, 1.5), (1.3, 4.0), (1000, 4500), (150, 800)]
        fits["pooled_all_uncapped_7band_z0to4500"], _, _ = fit_with_boot(pooled_m, pg_pool, 30, EDGES7, WIDE, pool, "pool-wide7")
        # sensitivity: drop gauges whose PARDIG total is < 25 mm (small-total noise)
        pg_big = pg_pool[pg_pool.P >= 25]
        fits["pooled_all_uncapped_7band_P_ge_25mm"], _, _ = fit_with_boot(pooled_m[pooled_m.station_id.isin(pg_big.station_id)], pg_big, 30, EDGES7, UNCAP, pool, "pool-big7")
        res["pooled_band_table_P_ge_25mm"] = band_table(pooled_m, pg_big)
        # Guayas box only (few highland gauges)
        pg_pb = pg_pool[pg_pool.box]
        if len(pg_pb) > 10:
            fits["pooled_box_uncapped_7band"], _, _ = fit_with_boot(pooled_m[pooled_m.box], pg_pb, 30, EDGES7, UNCAP, pool, "pool-box7")
    res["fits"] = fits
    res["fit_notes"] = dict(bounds_uncapped="lo 1.0-1.5, hi 1.3-4.0, z0 1000-3500 m, s 150-800 m", bounds_capped="hi 1.3-2.0",
                            pooled="all complete gauge-days 2016-01..2026-10-27 that pass QC, stations with >= 30 days; in practice Sep 1 - Oct 27 2026 plus a few short wet-season snapshots",
                            per_gauge_min_days=dict(Oct06_25=10, Sep2026=20, pooled=30))
    res["pooled_band_table"] = band_table(pooled_m, pg_pool)
    res["pooled_band_table_box"] = band_table(pooled_m[pooled_m.box], pg_pool[pg_pool.box])

    # ---------------- 4. robustness on the pooled sample
    rob = {}
    for b in ["3000-3500", "3500-4000", "4000+"]:
        q = pg_pool[pg_pool.band == b].merge(meta[["station_id", "code", "name"]], on="station_id")
        if not len(q): continue
        tot = q.G.sum() / q.P.sum(); loso = []
        for r in q.itertuples():
            qq = q[q.station_id != r.station_id]
            if len(qq): loso.append(dict(code=r.code, name=r.name, z=r.z, ratio=round(r.G / r.P, 2), P=round(r.P, 1), G=round(r.G, 1),
                                         band_ratio_without=round(float(qq.G.sum() / qq.P.sum()), 3)))
        loso = sorted(loso, key=lambda x: x["band_ratio_without"])
        top3 = q.sort_values("G", ascending=False).head(3)
        cells = q.groupby("cell").station_id.size()
        rob[b] = dict(total_ratio=round(float(tot), 3), n=int(len(q)), loso_min=loso[0]["band_ratio_without"] if loso else None,
                      loso_max=loso[-1]["band_ratio_without"] if loso else None, loso=loso,
                      top3_share_of_G=round(float(top3.G.sum() / q.G.sum()), 3),
                      ratio_without_top3_G=round(float(q.drop(top3.index).G.sum() / q.drop(top3.index).P.sum()), 3) if len(q) > 3 else None,
                      n_cells=int(len(cells)), stations_in_shared_cells=int(cells[cells > 1].sum()),
                      ratio_cell_mean=round(float(q.groupby("cell")[["G", "P"]].sum().pipe(lambda d: d.G / d.P).median()), 3))
    # >= 3000 m combined, and LOSO refit of hi (7band, no bootstrap)
    q = pg_pool[pg_pool.z >= 3000].merge(meta[["station_id", "code"]], on="station_id")
    hi_loso = []
    for r in q.itertuples():
        th = fit(pg_pool[pg_pool.station_id != r.station_id], EDGES7, UNCAP); hi_loso.append((r.code, round(th[1], 3)))
    his = [h for _, h in hi_loso]
    rob["ge3000_combined"] = dict(n=int(len(q)), total_ratio=round(float(q.G.sum() / q.P.sum()), 3),
                                  median_gauge_ratio=round(float((q.G / q.P).median()), 3),
                                  frac_gauges_ratio_gt2=round(float(((q.G / q.P) > 2).mean()), 3),
                                  hi_loso_range=[min(his), max(his)] if his else None,
                                  hi_loso_extremes=sorted(hi_loso, key=lambda x: x[1])[:2] + sorted(hi_loso, key=lambda x: x[1])[-2:])
    # season split of the high bands (same stations in Sep and Oct?)
    rob["sep_vs_oct_ge3000"] = {}
    for name in ("Sep2026", "Oct2026", "Oct06_25_2026"):
        pg = pgs[(name, "ecuador")]; qq = pg[pg.z >= 3000]
        rob["sep_vs_oct_ge3000"][name] = dict(n=int(len(qq)), total_ratio=round(float(qq.G.sum() / qq.P.sum()), 3) if len(qq) else None,
                                               median_P_total=round(float(qq.P.median()), 1) if len(qq) else None)
    # daily-amount dependence: ratio by PARDIG daily amount class, >= 3000 m, pooled
    hm = pooled_m[pooled_m.station_id.isin(pg_pool.station_id) & (pooled_m.elevation >= 3000)]
    cls = pd.cut(hm.sat_mm, [-.01, .1, 1, 5, 10, 1e9], labels=["<0.1", "0.1-1", "1-5", "5-10", ">10"])
    rob["ge3000_by_PARDIG_daily_class"] = hm.groupby(cls, observed=False).apply(
        lambda d: dict(days=int(len(d)), G=round(float(d.gauge.sum()), 1), P=round(float(d.sat_mm.sum()), 1))).to_dict()
    cls2 = pd.cut(hm.gauge, [-.01, .1, 1, 5, 10, 1e9], labels=["<0.1", "0.1-1", "1-5", "5-10", ">10"])
    rob["ge3000_by_gauge_daily_class"] = hm.groupby(cls2, observed=False).apply(
        lambda d: dict(days=int(len(d)), G=round(float(d.gauge.sum()), 1), P=round(float(d.sat_mm.sum()), 1))).to_dict()
    # Larger totals only: gauges with PARDIG total >= median of the band
    big = pg_pool[(pg_pool.z >= 3000)]; big = big[big.P >= big.P.median()]
    rob["ge3000_gauges_with_P_above_median"] = dict(n=int(len(big)), total_ratio=round(float(big.G.sum() / big.P.sum()), 3), min_P=round(float(big.P.min()), 1))
    res["robustness"] = rob

    pgp = pg_pool.merge(meta[["station_id", "code", "name", "latitude", "longitude"]], on="station_id")
    pgp.assign(ratio=pgp.G / pgp.P).round(3).to_csv(f"{H}/per_gauge.csv", index=False)
    json.dump(res, open(f"{H}/results.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))

    # ---------------- 5. figure
    zz = np.arange(0, 4601, 25)
    fig, ax = plt.subplots(figsize=(8.2, 5.0), dpi=140)
    sty = [("Sep2026", "#1F77B4", "o", "Sep 11-30 2026 gauges"), ("Oct2026", "#13294B", "o", "Oct 2026 gauges"),
           ("JanMay2025_frag", "#2CA02C", "D", "Jan-May 2025 snapshots (5-10 d)"), ("JanMay2026_frag", "#9467BD", "D", "Jan-May 2026 snapshots (5-10 d)")]
    for name, col, mk, lab_ in sty:
        if name.endswith("frag"):
            fr = dict((a, (b, c)) for a, b, c, _ in FRAG)[name]
            pg = per_gauge(window(pd.Timestamp(fr[0]), pd.Timestamp(fr[1]))[0], 5)
        else:
            pg = pgs[(name, "ecuador")]
        if not len(pg): continue
        ax.scatter(pg.z, pg.G / pg.P, s=np.clip(pg.P, 5, 400) / 3, color=col, marker=mk, alpha=.45 if not name.endswith("frag") else .85,
                   lw=0 if not name.endswith("frag") else .8, edgecolor="k" if name.endswith("frag") else None, label=lab_)
    cp = np.array([f(zz, b) for b in b_p7])
    ax.fill_between(zz, np.percentile(cp, 5, 0), np.percentile(cp, 95, 0), color="#FF5F05", alpha=.15, lw=0)
    ax.plot(zz, f(zz, th_p7), color="#FF5F05", lw=2.4, label="new fit, hi <= 4 (all days pooled, 90% day bootstrap)")
    ax.plot(zz, f(zz, [OLD["lo"], OLD["hi"], OLD["z0"], OLD["s"]]), color="#8E9090", lw=2, ls="--", label="current fit (Oct 6-25, hi capped at 2.0)")
    bt = pd.DataFrame(res["pooled_band_table"]).dropna(subset=["total_ratio"])
    mids = dict(zip(LAB7, [250, 1000, 2000, 2750, 3250, 3750, 4150]))
    ax.scatter([mids[b] for b in bt.band], bt.total_ratio, marker="s", s=70, color="#FF5F05", edgecolor="k", zorder=5, label="band total sum(G)/sum(P), pooled")
    for r in bt.itertuples():
        ax.annotate(f"n={r.n_gauges}", (mids[r.band], r.total_ratio), xytext=(6, 6), textcoords="offset points", fontsize=7)
    ax.axhline(2.0, color="k", lw=.6, ls=":")
    ax.set_xlabel("Gauge elevation (m)"); ax.set_ylabel("Gauge / PARDIG total"); ax.set_ylim(0, 4.5); ax.set_xlim(0, 4600)
    ax.set_title("INAMHI gauges / PARDIG-NRT by elevation (no full wet season in the ledger: Sep 11-Oct 27 2026 + snapshots)", fontsize=8.5)
    ax.grid(alpha=.3); ax.legend(fontsize=7, loc="upper left")
    fig.tight_layout(); fig.savefig(f"{H}/logistic_wet.png")
    print("done", flush=True)
