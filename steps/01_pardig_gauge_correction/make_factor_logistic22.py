"""Build pardig_factor_logistic22.npz (logistic, ceiling x2.2, regional adjustment tapered 1500-3000 m) and its two figures
(logistic_factor_22.png, pardig_factor_22_map.png). Reruns the Oct-2026 logistic fit (100-sample bootstrap) for the plot.
    PYTHONNOUSERSITE=1 python -I make_factor_logistic22.py      (py3 env)
"""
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
import netCDF4 as nc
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
for _ in range(100):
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
print(out["lo"],out["hi"],out["z0_m"],out["s_m"])

W = "/data/elnino-ec/a/snesbitt/wrfhydro"
g = nc.Dataset(f"{W}/domain/geo_em.guayas.nc"); H2 = np.asarray(g["HGT_M"][0]); LAT = np.asarray(g["XLAT_M"][0]); LON = np.asarray(g["XLONG_M"][0])
LO, HI, Z0, S = 1.19, 2.2, 2845.0, 229.0
L22 = lambda z: LO + (HI - LO) / (1 + np.exp(-(z - Z0) / S))
ADJ = ((500, 1.18), (1500, 1.21), (2500, 1.27), (99999, 1.74)); BAND = np.array([f for _, f in ADJ])[np.searchsorted([e for e, _ in ADJ], H2)]
Fo2 = np.load(f"{W}/calib5/pardig_factor.npz")["F"]; rel = Fo2 / BAND                 # regional relative adjustment (1 = coast prior 1.18)
w = np.clip((3000.0 - H2) / 1500.0, 0, 1); w = 0.5 - 0.5 * np.cos(np.pi * w)          # 1 below 1500 m -> 0 above 3000 m, smooth
F22 = (L22(H2) * (1 + w * (rel - 1))).astype(np.float32)
np.savez(f"{W}/calib5/pardig_factor_logistic22.npz", F=F22, note="logistic lo 1.19 hi 2.2 z0 2845 s 229, x regional adjustment tapered (cosine) from full below 1500 m to none above 3000 m")
print("F22 range %.2f-%.2f, domain mean %.3f (current %.3f); new/current %.2f-%.2f" % (F22.min(), F22.max(), F22.mean(), Fo2.mean(), (F22/Fo2).min(), (F22/Fo2).max()))
Hm = H2.ravel(); Fn = F22.ravel(); Fo = Fo2.ravel()
bins = np.arange(0, 4600, 200); mid = (bins[:-1] + bins[1:]) / 2; ib = np.digitize(Hm, bins) - 1
def q(F, p): return np.array([np.percentile(F[ib == k], p) if (ib == k).sum() > 5 else np.nan for k in range(len(mid))])
fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=140)
r = per.G / per.P
ax.scatter(per.z, r, s=np.clip(per.P, 5, 400) / 3, color="#8E9090", alpha=.6, lw=0, label="gauges (size = PARDIG total)")
ax.fill_between(zz, np.percentile(curves, 5, axis=0), np.percentile(curves, 95, axis=0), color="#FF5F05", alpha=.15, lw=0)
ax.plot(zz, f(zz, th), color="#FF5F05", lw=2.4, label="logistic fit, Oct 2026 (ceiling x2.0; 90% day bootstrap)")
ax.plot(zz, L22(zz), color="#FF5F05", lw=1.6, ls=":", label="logistic with ceiling x2.2")
ax.step([0] + edges[:-1] + [4500], [facs[0]] + facs, where="pre", color="#13294B", lw=1.2, ls="--", label="old step bands")
ax.fill_between(mid, q(Fn, 10), q(Fn, 90), color="#007E8E", alpha=.25, lw=0)
ax.plot(mid, q(Fn, 50), color="#007E8E", lw=2.2, label="new factor: logistic (ceiling x2.2) x regional, tapered 1,500-3,000 m (median, 10-90%)")
ax.plot(mid, q(Fo, 50), color="#13294B", lw=1.2, alpha=.7, label="current factor: regional x step bands (median)")
ax.set_xlabel("Elevation (m)"); ax.set_ylabel("Gauge / PARDIG total, or correction factor"); ax.set_ylim(0, 4); ax.set_xlim(0, 4500)
ax.grid(alpha=.3); ax.legend(fontsize=7.5, loc="upper left")
ax.set_title("PARDIG gauge correction vs elevation: INAMHI gauges 6-25 Oct 2026 and the factor applied to each 3 km cell", fontsize=8.5, loc="left")
fig.tight_layout(); fig.savefig("/data/elnino-ec/a/snesbitt/wrfhydro/calib5/logistic_factor_22.png")

import matplotlib.pyplot as plt2
fig, axs = plt.subplots(1, 2, figsize=(11, 5.4), dpi=120)
im = axs[0].pcolormesh(LON, LAT, F22, cmap="viridis", vmin=1.1, vmax=2.3, shading="auto"); axs[0].contour(LON, LAT, H2, [500, 1500, 2500, 3000], colors="w", linewidths=.5)
plt.colorbar(im, ax=axs[0], label="factor on raw PARDIG"); axs[0].set_title("(a) New factor: logistic x2.2 ceiling, regional tapered", loc="left", fontsize=10)
im = axs[1].pcolormesh(LON, LAT, F22 / Fo2, cmap="RdBu_r", vmin=0.7, vmax=1.3, shading="auto"); axs[1].contour(LON, LAT, H2, [500, 1500, 2500, 3000], colors="k", linewidths=.5)
plt.colorbar(im, ax=axs[1], label="new / current factor"); axs[1].set_title("(b) Change vs the current step-band factor", loc="left", fontsize=10)
for a in axs: a.set_xlabel("longitude")
axs[0].set_ylabel("latitude")
fig.text(.01, .01, "Contours 500/1500/2500/3000 m. Regional station adjustment at full strength below 1,500 m, fading (cosine) to none above 3,000 m.", fontsize=7.5, color="#707372")
fig.tight_layout(); fig.savefig("/data/elnino-ec/a/snesbitt/wrfhydro/calib5/pardig_factor_22_map.png", bbox_inches="tight")
