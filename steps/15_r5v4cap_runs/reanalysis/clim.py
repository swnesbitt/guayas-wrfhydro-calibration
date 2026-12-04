"""River climatology from the round 5 + v4cap reanalysis (../flow/<day>.npz) for the Tablero (research; nothing published).

Per reach (Route_Link row id = reaches.json "id"):
  percentiles  daily-mean flow p50/p75/p90/p95/p99, all-year and by calendar month, BASELINE = full years 2017-2025
               (9 years; 2016 is spin-up, the 2026 season is kept out so it can be judged against the baseline)
  annual max   per water year Oct-Sep, WY2017 (Oct 2016-Sep 2017) .. WY2025 (Oct 2024-Sep 2025) = 9 maxima of the daily
               mean and of the hourly flow; Oct-Dec 2016 come from the second 2016 pass (spun up).  WY2026 (in progress)
               is not used.
  return lvls  2/5/10-yr: Gumbel by L-moments and empirical (Gringorten plotting positions, linear in the Gumbel variate)
               flags: n_lt_8 (fewer than 8 maxima), unstable (L2 <= 0, or the leave-one-out Gumbel 10-yr level moves by
               more than 25 %, or all maxima ~0), dam_affected (reach on the Daule-Peripa lake or downstream of it)
  season 2026  fraction of days 2025-10-01..latest with daily mean above the baseline p95 (GEOGLOWS check)

    python clim.py            -> reach_clim.json.gz, reach_clim.npz, lacapilla.csv, sanity.json (+ printed summary)
Python: py3 env, PYTHONNOUSERSITE=1, -I.
"""
import sys, glob, gzip, json, os, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd, netCDF4 as nc

RA = Path("/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap")
OUT = RA / "clim"
DOM = Path("/data/elnino-ec/a/snesbitt/wrfhydro/calib4/domains/full_pd_c4r5")
CELEC = Path("/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv")
LACAP = 1520
GAUGE = dict(u=1058.8, a=319.4, years=32, period="1988-2026", src="python/rri-view/export.py LACAPILLA_RP (gauge Gumbel, daily annual max)")
PCT = (50, 75, 90, 95, 99)
T = (2, 5, 10)
BASE = (2017, 2025)
WY = list(range(2017, 2026))
SEASON0 = dt.date(2025, 10, 1)


def load():
    fs = sorted(glob.glob(f"{RA}/flow/*.npz"))
    days, dmean, dmax = [], [], []
    for f in fs:
        z = np.load(f); q = z["q"]
        days.append(dt.datetime.strptime(os.path.basename(f)[:8], "%Y%m%d").date())
        dmean.append(q.mean(0)); dmax.append(q.max(0))
    return pd.DatetimeIndex(days), np.array(dmean, np.float32), np.array(dmax, np.float32)


def gumbel_lmom(x):
    x = np.sort(np.asarray(x, float)); n = len(x)
    b0 = x.mean(); b1 = np.sum(np.arange(n) / (n - 1) * x) / n
    l2 = 2 * b1 - b0; a = l2 / np.log(2); u = b0 - 0.5772156649 * a
    return u, a, l2


def gq(u, a, t):
    return u - a * np.log(-np.log(1 - 1 / t))


def empirical(x, t):
    x = np.sort(np.asarray(x, float))[::-1]; n = len(x)
    p = (np.arange(1, n + 1) - 0.44) / (n + 0.12)              # exceedance probability, Gringorten
    yv = -np.log(-np.log(1 - p)); yt = -np.log(-np.log(1 - 1 / t))
    return float(np.interp(yt, yv[::-1], x[::-1])) if yv.min() <= yt <= yv.max() else np.nan


def downstream_of_lake():
    """Reaches flagged lake=1 in the production reaches.json (same Route_Link topology) and everything downstream."""
    F = json.load(gzip.open("/data/elnino-ec/a/snesbitt/wrfhydro/ops/prod_store/static/reaches.json"))["features"]
    on = {f["properties"]["id"] for f in F if f["properties"].get("lake")}
    rl = nc.Dataset(DOM / "Route_Link.nc"); link = np.asarray(rl["link"][:]); to = np.asarray(rl["to"][:])
    row = {int(l): i for i, l in enumerate(link)}
    out = set(on)
    for i in on:
        j = i
        while int(to[j]) in row:
            j = row[int(to[j])]; out.add(j)
    return out


def kge(sim, obs):
    r = np.corrcoef(sim, obs)[0, 1]; a = sim.std() / obs.std(); b = sim.mean() / obs.mean()
    return float(1 - np.sqrt((r - 1) ** 2 + (a - 1) ** 2 + (b - 1) ** 2)), float(r), float(b)


def main():
    days, dm, dx = load()
    n_r = dm.shape[1]
    print(f"{len(days)} days {days[0]:%Y-%m-%d}..{days[-1]:%Y-%m-%d}, {n_r} reaches")
    base = (days.year >= BASE[0]) & (days.year <= BASE[1])
    P = np.percentile(dm[base], PCT, axis=0).T                       # (n_r, 5)
    PM = np.stack([np.percentile(dm[base & (days.month == m)], PCT, axis=0).T for m in range(1, 13)], 1)  # (n_r, 12, 5)
    wy = np.where(days.month >= 10, days.year + 1, days.year)
    AMd = np.full((len(WY), n_r), np.nan, np.float32); AMh = AMd.copy(); ndays_wy = []
    for k, y in enumerate(WY):
        s = wy == y; ndays_wy.append(int(s.sum()))
        if s.sum() >= 330:
            AMd[k] = dm[s].max(0); AMh[k] = dx[s].max(0)
    dam = downstream_of_lake()
    RL = {}
    for name, AM in (("daily", AMd), ("hourly", AMh)):
        G = np.full((n_r, 3), np.nan); E = G.copy(); n = np.zeros(n_r, int); flag = [[] for _ in range(n_r)]
        for i in range(n_r):
            x = AM[:, i]; x = x[np.isfinite(x)]; n[i] = len(x)
            if n[i] < 8: flag[i].append("n_lt_8")
            if n[i] < 3 or x.max() < 1e-3:
                flag[i].append("unstable"); continue
            u, a, l2 = gumbel_lmom(x)
            G[i] = [gq(u, a, t) for t in T]; E[i] = [empirical(x, t) for t in T]
            loo = [gq(*gumbel_lmom(np.delete(x, j))[:2], 10) for j in range(len(x))]
            if l2 <= 0 or (max(loo) - min(loo)) > 0.25 * G[i, 2]: flag[i].append("unstable")
        RL[name] = dict(G=G, E=E, n=n, flag=flag)
    sea = np.array([d.date() >= SEASON0 for d in days])
    frac95 = (dm[sea] > P[:, 3]).mean(0) if sea.any() else np.full(n_r, np.nan)
    # outputs
    np.savez_compressed(OUT / "reach_clim.npz", pct=np.array(PCT), p=P, p_month=PM, wy=np.array(WY), amax_daily=AMd,
                        amax_hourly=AMh, T=np.array(T), gumbel_daily=RL["daily"]["G"], emp_daily=RL["daily"]["E"],
                        gumbel_hourly=RL["hourly"]["G"], emp_hourly=RL["hourly"]["E"], frac_above_p95_2026=frac95)
    r3 = lambda v: None if not np.isfinite(v) else float(f"{v:.3g}")
    reaches = []
    for i in range(n_r):
        fl = sorted(set(RL["daily"]["flag"][i]) | ({"dam_affected"} if i in dam else set()))
        reaches.append(dict(id=i, p=[r3(v) for v in P[i]], pm=[[r3(v) for v in PM[i, m]] for m in range(12)],
                            rl_daily_gumbel=[r3(v) for v in RL["daily"]["G"][i]], rl_daily_emp=[r3(v) for v in RL["daily"]["E"][i]],
                            rl_hourly_gumbel=[r3(v) for v in RL["hourly"]["G"][i]], rl_hourly_emp=[r3(v) for v in RL["hourly"]["E"][i]],
                            n_amax=int(RL["daily"]["n"][i]), flags=fl, frac_above_p95_2026=r3(frac95[i])))
    meta = dict(v=1, source="WRF-Hydro round 5 + rri4 + v4cap reanalysis (reanalysis_r5v4cap), gauge-scaled PARDIG",
                generated=f"{dt.datetime.utcnow():%Y-%m-%dT%H:%MZ}", id="Route_Link row = reaches.json feature id",
                percentiles=dict(pct=list(PCT), stat="daily-mean flow m3/s", baseline=f"{BASE[0]}-01-01..{BASE[1]}-12-31",
                                 pm="by calendar month Jan..Dec"),
                return_levels=dict(T=list(T), amax=f"water year Oct-Sep, WY{WY[0]}..WY{WY[-1]}", fit="Gumbel L-moments; "
                                   "empirical Gringorten", daily="annual max of daily mean", hourly="annual max of hourly flow"),
                season_2026=f"{SEASON0}..{days[-1]:%Y-%m-%d}", days=len(days), wy_days=dict(zip(map(str, WY), ndays_wy)))
    data = gzip.compress(json.dumps(dict(meta=meta, reaches=reaches), separators=(",", ":")).encode(), 6)
    tmp = OUT / "reach_clim.json.gz.tmp"; tmp.write_bytes(data); os.chmod(tmp, 0o644); os.replace(tmp, OUT / "reach_clim.json.gz")
    # sanity
    S = dict()
    lc = pd.DataFrame(dict(mean=dm[:, LACAP]), index=days)
    try:
        hrs = []
        for f in sorted(glob.glob(f"{RA}/flow/*.npz")):
            z = np.load(f); hrs.append(pd.Series(z["q"][:, LACAP], index=pd.to_datetime(z["hours_ending"])))
        h = pd.concat(hrs); h.index = h.index - pd.Timedelta(hours=5)                   # Ecuador local days like CELEC
        g = h.groupby(h.index.normalize()); loc = g.mean()[g.size() == 24]
        c = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date")["Q_lacapilla"]
        j = pd.concat(dict(sim=loc, obs=c), axis=1).dropna()
        yr = {}
        for y, d in j.groupby(j.index.year):
            if len(d) >= 30:
                k, r, b = kge(d.sim.values, d.obs.values); yr[int(y)] = dict(days=len(d), ratio=round(b, 2), r=round(r, 2), kge=round(k, 2))
        k, r, b = kge(j.sim.values, j.obs.values)
        S["celec_lacapilla"] = dict(by_year=yr, all=dict(days=len(j), ratio=round(b, 2), r=round(r, 2), kge=round(k, 2)))
    except Exception as e:
        S["celec_lacapilla"] = dict(error=repr(e)[:200])
    S["lacapilla_rl"] = dict(reanalysis_daily_gumbel=[round(v) for v in RL["daily"]["G"][LACAP]],
                             reanalysis_daily_emp=[round(v) if np.isfinite(v) else None for v in RL["daily"]["E"][LACAP]],
                             reanalysis_hourly_gumbel=[round(v) for v in RL["hourly"]["G"][LACAP]],
                             gauge_gumbel=[round(gq(GAUGE["u"], GAUGE["a"], t)) for t in T], gauge=GAUGE,
                             amax_daily=[round(float(v)) for v in AMd[:, LACAP]], flags=reaches[LACAP]["flags"])
    S["lacapilla_pct"] = dict(all_year=[round(float(v)) for v in P[LACAP]],
                              by_month={m + 1: [round(float(v)) for v in PM[LACAP, m]] for m in range(12)})
    ok = np.isfinite(frac95) & (P[:, 3] > 0.01)
    S["season_2026_above_p95"] = dict(days=int(sea.sum()), lacapilla=r3(frac95[LACAP]), median_reach=r3(np.median(frac95[ok])),
                                      p90_reach=r3(np.percentile(frac95[ok], 90)), max_reach=r3(frac95[ok].max()),
                                      reaches_over_0p25=int((frac95[ok] > 0.25).sum()), n=int(ok.sum()), expected=0.05)
    S["flags"] = dict(n_lt_8=int(sum("n_lt_8" in r["flags"] for r in reaches)),
                      unstable=int(sum("unstable" in r["flags"] for r in reaches)),
                      dam_affected=int(sum("dam_affected" in r["flags"] for r in reaches)))
    (OUT / "sanity.json").write_text(json.dumps(S, indent=1))
    pd.DataFrame(dict(pct=[f"p{p}" for p in PCT], all_year=P[LACAP], **{f"m{m + 1:02d}": PM[LACAP, m] for m in range(12)})) \
        .round(0).to_csv(OUT / "lacapilla.csv", index=False)
    print(json.dumps(S, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
