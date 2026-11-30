"""Smooth (logistic) PARDIG gauge-scaling factor vs elevation, refit to the same gauge data as the step bands in
verif config.PARDIG_ADJ_BANDS: INAMHI hourly gauges (ec-gauges archive, latest version, screened) summed to UTC days,
against PARDIG-NRT daily at the sites (verif sat/pardig.parquet), UTC days 2026-10-06..2026-10-25.

    f(z) = lo + (hi - lo) / (1 + exp(-(z - z0) / s))

Fit: match each step band's total ratio sum(G)/sum(P) (plus a small per-gauge term); was: weighted least squares on the per-gauge totals, minimize sum_i (G_i - f(z_i) P_i)^2 / P_i (variance ~ amount), so the
fit preserves totals the way the band ratios sum(G)/sum(P) do.  90% ranges from a day-block bootstrap (resample days).
    PYTHONNOUSERSITE=1 python -I fit_logistic_factor.py      (py3 env) -> logistic_factor.json, logistic_factor.png
"""
import json, os, sys
import numpy as np, pandas as pd
from scipy.optimize import minimize
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, "/data/keeling/a/snesbitt/python/wrf-verif")
from verif import config as C, gauges, sat

H = os.path.dirname(os.path.abspath(__file__))
D0, D1 = pd.Timestamp("2026-10-06"), pd.Timestamp("2026-10-25")
days = pd.date_range(D0, D1)
st = pd.read_parquet(C.STATIONS)
obs, nbad = gauges.hourly(pd.Timestamp(D0, tz="UTC") + pd.Timedelta(hours=1), pd.Timestamp(D1, tz="UTC") + pd.Timedelta(hours=24))
obs, rep = gauges.screen(obs, st)
obs["day"] = (obs.valid_time - pd.Timedelta(hours=1)).dt.tz_convert(None).dt.floor("D")     # hour ending -> UTC day
g = obs.groupby(["station_id", "day"]).obs_mm.agg(["sum", "size"]).reset_index()
g = g[g["size"] >= 24].rename(columns={"sum": "gauge"})[["station_id", "day", "gauge"]]
p = sat._pardig(st, days)[["station_id", "day", "sat_mm"]]
m = g.merge(p, on=["station_id", "day"]).merge(st[["station_id", "elevation"]], on="station_id")
m = m[np.isfinite(m.elevation)]
per = m.groupby("station_id").agg(G=("gauge", "sum"), P=("sat_mm", "sum"), z=("elevation", "first"), n=("day", "size")).reset_index()
per = per[(per.n >= 10) & (per.P > 1) & (per.G > 0)]
print(f"{len(per)} gauges, {int(per.n.sum())} gauge-days; sentinel rows dropped {nbad}")


def f(z, th):
    lo, hi, z0, s = th
    return lo + (hi - lo) / (1 + np.exp(-(z - z0) / s))


def fit(df):
    G, P, z = df.G.values, df.P.values, df.z.values
    bi = np.searchsorted([b for b, _ in C.PARDIG_ADJ_BANDS], z)           # band-total matching: each elevation band's
    def obj(th):                                                       # sum(f P) should equal its sum(G), as the steps do
        fp = f(z, th) * P
        return sum((G[bi == k].sum() - fp[bi == k].sum()) ** 2 / P[bi == k].sum() for k in np.unique(bi)) \
            + 1e-3 * np.sum((G - fp) ** 2 / P)                         # small per-gauge term to settle the shape
    best = None
    for z0 in (1500, 2000, 2500, 3000):
        for s in (150, 300, 600):
            r = minimize(obj, [1.2, 1.7, z0, s], method="L-BFGS-B", bounds=BOUNDS)
            if best is None or r.fun < best.fun:
                best = r
    return best.x


# The upper plateau is not identified by October gauges (few above 3300 m, small totals): cap it at the top of the
# current top band's 90% range (1.93 -> 2.0); keep the transition at least 150 m wide so it stays smooth.
BOUNDS = [(1.0, 1.5), (1.3, 2.0), (1000, 3500), (150, 800)]


th = fit(per)
# day-block bootstrap
rng = np.random.default_rng(0); boots = []
md = m.copy()
for _ in range(300):
    ds = rng.choice(days, len(days), replace=True)
    b = pd.concat([md[md.day == d] for d in ds])
    pb = b.groupby("station_id").agg(G=("gauge", "sum"), P=("sat_mm", "sum"), z=("elevation", "first"), n=("day", "size")).reset_index()
    pb = pb[(pb.n >= 10) & (pb.P > 1) & (pb.G > 0)]
    boots.append(fit(pb))
boots = np.array(boots)
zz = np.arange(0, 4501, 50)
curves = np.array([f(zz, b) for b in boots])
edges = [b for b, _ in C.PARDIG_ADJ_BANDS]; facs = [fa for _, fa in C.PARDIG_ADJ_BANDS]
band = np.array(facs)[np.searchsorted(edges, per.z.values)]
out = dict(bounds="lo 1.0-1.5, hi 1.3-2.0 (capped), z0 1000-3500 m, s 150-800 m", form="lo + (hi - lo) / (1 + exp(-(z - z0) / s)), z in m", lo=round(th[0], 3), hi=round(th[1], 3),
           z0_m=round(th[2], 0), s_m=round(th[3], 0), period="2026-10-06..2026-10-25 UTC days", gauges=int(len(per)),
           ci90={k: [round(float(np.percentile(boots[:, i], 5)), 3), round(float(np.percentile(boots[:, i], 95)), 3)]
                 for i, k in enumerate(("lo", "hi", "z0_m", "s_m"))},
           total_ratio_check=dict(step=round(float((band * per.P).sum() / per.G.sum()), 3),
                                  logistic=round(float((f(per.z.values, th) * per.P).sum() / per.G.sum()), 3)),
           factor_at={int(z): round(float(f(z, th)), 3) for z in (0, 500, 1000, 1500, 2000, 2500, 3000, 3500, 4000)})
json.dump(out, open(f"{H}/logistic_factor.json", "w"), indent=1)
print(json.dumps(out, indent=1))

fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=140)
r = per.G / per.P
ax.scatter(per.z, r, s=np.clip(per.P, 5, 400) / 3, color="#8E9090", alpha=.6, lw=0, label="gauges (size = PARDIG total)")
ax.fill_between(zz, np.percentile(curves, 5, axis=0), np.percentile(curves, 95, axis=0), color="#FF5F05", alpha=.15, lw=0)
ax.plot(zz, f(zz, th), color="#FF5F05", lw=2.4, label="logistic fit (90% day bootstrap)")
ax.step([0] + edges[:-1] + [4500], [facs[0]] + facs, where="pre", color="#13294B", lw=1.6, label="current step bands")
ax.set_xlabel("Gauge elevation (m)"); ax.set_ylabel("Gauge / PARDIG total"); ax.set_ylim(0, 4); ax.set_xlim(0, 4500)
ax.grid(alpha=.3); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(f"{H}/logistic_factor.png")
