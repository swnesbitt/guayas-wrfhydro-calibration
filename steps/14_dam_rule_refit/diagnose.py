"""Step 1: diagnose the current flood_v3 rule against CELEC 2013-2026 (offline mirror, observed natural inflow + Baba
climatology) and split CELEC's release variance into seasonal/storage-driven vs day-to-day dispatch.
    python -I diagnose.py  -> diag_current_rule.csv, diag_dispatch.csv, diag_continuous.csv (printed too)
"""
import os, sys
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import core as C, rule_mirror as M


def current_rule(df):
    rows = []
    p = M.v3_params()
    for init in ("obs", "clim"):
        for y in C.YEARS:
            t = C.run_season(df, p, y, init)
            for w in ("Jan-May", "WY"):
                rows.append(dict(year=y, init=init, window=w, **C.season_scores(t, w)))
    T = pd.DataFrame(rows).round(3); T.to_csv(f"{D}/diag_current_rule.csv", index=False)
    return T


def continuous(df):
    s = df.loc["2012-12-31":]
    R, H, SP, FL = M.run(M.v3_params(), s.index, s.inflow_tot.values, float(s.stor.iloc[0]))
    t = pd.DataFrame({"rel_sim": R, "lev_sim": H, "spill_sim": C.spill_sim(R, FL), "rel_obs": s.rel.values,
                      "lev_obs": s.lev.values, "spill_obs": s.spill_obs.values}, index=s.index)
    rows = []
    for y in C.YEARS:
        u = t[t.index.year == y]
        rows.append(dict(year=y, **C.season_scores(u, "Jan-May")))
    T = pd.DataFrame(rows).round(3); T.to_csv(f"{D}/diag_continuous.csv", index=False)
    return T, t


def dispatch(df):
    """Variance of CELEC daily release_river split by time scale (centered running means), per season and pooled."""
    x = df.rel.loc["2013-01-01":"2026-11-04"]
    sm = {k: x.rolling(k, center=True, min_periods=1).mean() for k in (7, 15, 30, 91)}
    trend30 = sm[30]
    dow = (x - sm[7].rolling(5, center=True, min_periods=1).mean()).groupby(x.index.dayofweek).transform("mean")
    rows = []
    for y in C.YEARS + ["all"]:
        for w in ("Jan-May", "WY"):
            if y == "all":
                m = (x.index.month <= 5) if w == "Jan-May" else np.ones(len(x), bool)
            else:
                a, b = C.season_days(y); m = (x.index >= a) & (x.index <= b)
                if w == "Jan-May": m &= x.index.month <= 5
            xx = x[m]; v = xx.var()
            r = dict(year=y, window=w, n=int(m.sum()), mean=xx.mean(), std=xx.std())
            for k in (7, 15, 30):
                r[f"var_below_{k}d"] = float((xx - sm[k][m]).var() / v)            # share of variance faster than k days
                r[f"r_daily_vs_{k}d"] = float(np.corrcoef(xx, sm[k][m])[0, 1])     # ceiling r for a k-day-smooth rule
                r[f"kge_ceiling_{k}d"] = C.metrics(xx, sm[k][m])["kge"]
            r["var_weekly_cycle"] = float(dow[m].var() / v)                        # fixed day-of-week pattern
            r["var_seasonal_91d"] = float(sm[91][m].var() / v)
            rows.append(r)
    T = pd.DataFrame(rows); T.to_csv(f"{D}/diag_dispatch.csv", index=False, float_format="%.4f")
    dowmean = (x - sm[7].rolling(5, center=True, min_periods=1).mean()).groupby(x.index.dayofweek).mean()
    return T, dowmean


def main():
    df = C.load("ops")
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    T = current_rule(df)
    cols = ["year", "rel_kge", "rel_r", "rel_bias", "rel7_kge", "rel7_r", "lev_rmse", "lev_bias", "lev_max_sim",
            "lev_max_obs", "spill_days_obs", "spill_days_sim", "spill_hit_rate", "spill_far", "cap_days_sim"]
    for init in ("obs", "clim"):
        for w in ("Jan-May", "WY"):
            print(f"\n== current rule, init {init}, {w}")
            u = T[(T.init == init) & (T.window == w)]
            print(u[cols].to_string(index=False)); print("mean", u[cols[1:]].mean().round(3).to_dict())
    Tc, _ = continuous(df)
    print("\n== continuous 2013-2026 from observed 2012-12-31 level, Jan-May"); print(Tc[cols].to_string(index=False))
    Td, dow = dispatch(df)
    print("\n== dispatch decomposition"); print(Td.round(3).to_string(index=False))
    print("day-of-week mean anomaly (Mon=0):", dow.round(1).to_dict())
    # true-total forcing sensitivity
    dt = C.load("true"); u = []
    for y in C.YEARS:
        u.append(dict(year=y, **C.season_scores(C.run_season(dt, M.v3_params(), y, "obs"), "Jan-May")))
    print("\n== current rule, TRUE total inflow, init obs, Jan-May means:",
          pd.DataFrame(u)[cols[1:]].mean().round(3).to_dict())


if __name__ == "__main__":
    main()
