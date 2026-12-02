"""Shared data, seasons, metrics and the fast (numba) objective for the Daule-Peripa rule refit.  CELEC read in place.

Forcing (rule input = TOTAL inflow):
  'ops'  = natural inflow (CELEC inflow - transfer_from_baba) + baba_clim(month), as WRF-Hydro sees it (default);
           before CELEC records the Baba transfer (2015-08-06) the natural part cannot be separated, so the CELEC total
           inflow is used there.
  'true' = CELEC inflow (the total that closes CELEC's water balance to < 1 m3/s/yr).
Seasons = water years 1 Oct -> 30 Sep, named by the Jan-May year (2013 starts 2012-12-31, 2026 ends 2026-11-04).
Spill day: obs = release_river - turbined > 10 m3/s; sim = flood term + capacity overflow > 10 m3/s or R > 410 m3/s
(410 = CELEC 99th-percentile turbined flow).  Spill timing is scored on "spill weeks" (any spill within +-3 days).
"""
import math
import numpy as np, pandas as pd
from numba import njit
import rule_mirror as M

CELEC = "/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv"
YEARS = list(range(2013, 2027))
WET = [2017, 2019, 2023, 2025]; POOR = [2018, 2020, 2024]
QTURB = 410.0


def load(forcing="ops"):
    c = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date").asfreq("D")
    nat = (c.inflow - c.transfer_from_baba.fillna(0)).clip(lower=0)
    if forcing == "ops":
        tot = nat + M.BABA[c.index.month.values - 1]
        tot[c.index < "2015-08-06"] = c.inflow[c.index < "2015-08-06"].clip(lower=0)
    else:
        tot = c.inflow.clip(lower=0)
    df = pd.DataFrame({"inflow_tot": tot, "nat": nat, "rel": c.release_river, "lev": c.level_res,
                       "stor": M.vol_np(c.level_res.values) if hasattr(M, "vol_np") else
                       (4.4492 * c.level_res ** 2 - 473.0146 * c.level_res + 11320.0802) * 1e6,
                       "nonturb": c.release_river - c.turbined, "capilla": c.Q_lacapilla})
    df["spill_obs"] = (df.nonturb > 10).astype(np.int8)
    return df


def season_days(y):
    a = pd.Timestamp("2012-12-31") if y == 2013 else pd.Timestamp(f"{y - 1}-10-01")
    b = pd.Timestamp("2026-11-04") if y == 2026 else pd.Timestamp(f"{y}-09-30")
    return a, b


def s0(df, y, init):
    a, _ = season_days(y)
    if init == "clim" and y != 2013: return M.S0_CLIM
    return float(df.stor.loc[a - pd.Timedelta(days=1)] if (a - pd.Timedelta(days=1)) in df.index else df.stor.loc[a])


class Pack:
    """All seasons concatenated for the numba objective."""
    def __init__(self, df, years, init="obs"):
        I, Ro, Ho, So, mon, dom, ndm, ndp, jm, st, s0s = [], [], [], [], [], [], [], [], [], [0], []
        for y in years:
            a, b = season_days(y); s = df.loc[a:b]
            m_, d_, n_, p_ = M.calendar(s.index)
            I.append(s.inflow_tot.values); Ro.append(s.rel.values); Ho.append(s.lev.values)
            So.append(s.spill_obs.values); mon.append(m_); dom.append(d_); ndm.append(n_); ndp.append(p_)
            jm.append(((s.index.month >= 1) & (s.index.month <= 5)).astype(np.int8))
            st.append(st[-1] + len(s)); s0s.append(s0(df, y, init))
        cat = lambda L, t=float: np.concatenate(L).astype(t)
        self.I, self.Ro, self.Ho = cat(I), cat(Ro), cat(Ho)
        self.So = cat(So, np.int8); self.jm = cat(jm, np.int8)
        self.mon, self.dom = cat(mon, np.int64), cat(dom, np.int64)
        self.ndm, self.ndp = cat(ndm), cat(ndp)
        self.st = np.array(st, np.int64); self.s0 = np.array(s0s); self.years = list(years)


@njit(cache=True)
def _kge(o, s):
    n = o.shape[0]
    mo = o.mean(); ms = s.mean()
    so = o.std(); ss = s.std()
    if so == 0 or ss == 0 or mo == 0 or ms == 0: return -9.0
    r = ((o - mo) * (s - ms)).mean() / (so * ss)
    b = ms / mo; g = (ss / ms) / (so / mo)
    return 1.0 - math.sqrt((r - 1) ** 2 + (b - 1) ** 2 + (g - 1) ** 2)


@njit(cache=True)
def _roll7(x):
    n = x.shape[0]; out = np.empty(n)
    for i in range(n):
        a = max(0, i - 3); b = min(n, i + 4); out[i] = x[a:b].mean()
    return out


@njit(cache=True)
def _wk(f):
    n = f.shape[0]; out = np.zeros(n, np.int8)
    for i in range(n):
        if f[i]:
            for j in range(max(0, i - 3), min(n, i + 4)): out[j] = 1
    return out


@njit(cache=True)
def evaluate(r0, b, rmin, rmax, hs, cs, window, kmon, tgt, I, Ro, Ho, So, jm, mon, dom, ndm, ndp, st, s0s, only_jm):
    """per season: kge_daily, kge_7d, level_rmse, level_bias, hits, misses, false alarms (spill weeks), r_daily."""
    ns = st.shape[0] - 1; out = np.zeros((ns, 8))
    h0 = np.zeros(64)
    for s in range(ns):
        a = st[s]; e = st[s + 1]
        R, H, SP, FL = M.simulate(r0, b, rmin, rmax, hs, cs, window, kmon, tgt, I[a:e], mon[a:e], dom[a:e], ndm[a:e],
                                  ndp[a:e], s0s[s], h0, 0)
        ssim = np.zeros(e - a, np.int8)
        for i in range(e - a):
            if FL[i] > 10.0 or R[i] > 410.0: ssim[i] = 1
        r7s = _roll7(R); r7o = _roll7(Ro[a:e])
        ws = _wk(ssim); wo = _wk(So[a:e])
        if only_jm:
            m = jm[a:e] == 1
        else:
            m = np.ones(e - a, np.bool_)
        o = Ro[a:e][m]; sm = R[m]
        out[s, 0] = _kge(o, sm); out[s, 1] = _kge(r7o[m], r7s[m])
        dh = H[m] - Ho[a:e][m]
        out[s, 2] = math.sqrt((dh * dh).mean()); out[s, 3] = dh.mean()
        wsm = ws[m]; wom = wo[m]
        out[s, 4] = ((wsm == 1) & (wom == 1)).sum(); out[s, 5] = ((wsm == 0) & (wom == 1)).sum()
        out[s, 6] = ((wsm == 1) & (wom == 0)).sum()
        mo = o.mean(); ms_ = sm.mean()
        out[s, 7] = ((o - mo) * (sm - ms_)).mean() / (o.std() * sm.std() + 1e-12)
    return out


W = dict(level=0.35, k7=0.35, spill=0.20, daily=0.10)


def objective_from(out):
    lev = np.mean(out[:, 2]) / 2.0
    k7 = np.mean(1 - np.clip(out[:, 1], -2, 1)); kd = np.mean(1 - np.clip(out[:, 0], -2, 1))
    h, m, f = out[:, 4].sum(), out[:, 5].sum(), out[:, 6].sum()
    csi = h / (h + m + f) if (h + m + f) > 0 else 1.0
    return W["level"] * lev + W["k7"] * k7 + W["spill"] * (1 - csi) + W["daily"] * kd


def eval_pack(p, P, only_jm=False):
    return evaluate(float(p["r0"]), float(p["b"]), float(p["rmin"]), float(p["rmax"]), float(p["hs"]), float(p["cs"]),
                    int(p["window"]), M.kvec(p), np.asarray(p.get("tgt", np.zeros(12)), float),
                    P.I, P.Ro, P.Ho, P.So, P.jm, P.mon, P.dom, P.ndm, P.ndp, P.st, P.s0, only_jm)


def metrics(o, s):
    """score5.metrics form (KGE 2012, gamma = CV ratio)."""
    o = np.asarray(o, float); s = np.asarray(s, float)
    r = float(np.corrcoef(o, s)[0, 1]); b = float(s.mean() / o.mean())
    g = float((s.std() / s.mean()) / (o.std() / o.mean()))
    return dict(kge=1 - math.sqrt((r - 1) ** 2 + (b - 1) ** 2 + (g - 1) ** 2), r=r, bias=b, gamma=g)


def spill_sim(R, FL):
    return ((np.asarray(FL) > 10) | (np.asarray(R) > QTURB)).astype(np.int8)


def wk(f):
    return _wk(np.asarray(f, np.int8))


def run_season(df, p, y, init="obs", inflow=None):
    a, b = season_days(y); s = df.loc[a:b]
    q = s.inflow_tot.values if inflow is None else inflow
    R, H, SP, FL = M.run(p, s.index, q, s0(df, y, init))
    return pd.DataFrame({"rel_sim": R, "lev_sim": H, "spill_sim": spill_sim(R, FL), "rel_obs": s.rel.values,
                         "lev_obs": s.lev.values, "spill_obs": s.spill_obs.values, "inflow_tot": q}, index=s.index)


def season_scores(t, window="Jan-May"):
    t = t.copy(); t["r7s"] = t.rel_sim.rolling(7, center=True, min_periods=1).mean()
    t["r7o"] = t.rel_obs.rolling(7, center=True, min_periods=1).mean()
    t["ws"] = wk(t.spill_sim.values); t["wo"] = wk(t.spill_obs.values)
    if window == "Jan-May": t = t[t.index.month <= 5]
    md = metrics(t.rel_obs, t.rel_sim); m7 = metrics(t.r7o, t.r7s)
    dh = t.lev_sim - t.lev_obs
    so, ss = t.spill_obs.values == 1, t.spill_sim.values == 1
    wo, ws = t.wo.values == 1, t.ws.values == 1
    return dict(rel_kge=md["kge"], rel_r=md["r"], rel_bias=md["bias"], rel7_kge=m7["kge"], rel7_r=m7["r"],
                lev_rmse=float(np.sqrt((dh ** 2).mean())), lev_bias=float(dh.mean()), lev_max_sim=float(t.lev_sim.max()),
                lev_max_obs=float(t.lev_obs.max()), spill_days_obs=int(so.sum()), spill_days_sim=int(ss.sum()),
                spill_hit_rate=float((so & ws).sum() / so.sum()) if so.sum() else np.nan,   # obs spill days with sim spill within +-3 d
                spill_far=float((ss & ~wo).sum() / ss.sum()) if ss.sum() else np.nan,     # sim spill days with no obs spill within +-3 d
                cap_days_sim=int((t.lev_sim >= 84.999).sum()))
