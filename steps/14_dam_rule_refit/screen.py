"""Capped-ceiling / asymmetric screen of the flood_v4 k20 rule with the MODEL inflow (2026-12-01, Steve: "Should I run
the capped-ceiling screen? yes").  Offline: no WRF-Hydro runs.

Forcing: each season's Daule-Peripa inflow from the coupled it010_0_k20 run (lake_hourly.csv, UTC days, from 1 Oct;
the upstream inflow does not depend on the rule -- checked against the k142 runs) + Baba climatology, 1 Oct S0_clim:
exactly what the coupled runs saw (coupled_mirror_check.csv: mirror vs coupled r >= 0.9986).

Anchor = the coupled k20 run.  For a variant v:
  dR_utc = mirror(v) - mirror(k20)  (UTC days);  local day d = 19/24 dR_utc[d] + 5/24 dR_utc[d+1]   (UTC-5)
  release_v = k20 coupled release + dR;  level_v likewise;  spill flags from mirror(v)
  La Capilla_v = La Capilla_k20 + w * dR(lags 0-3)   (capilla.py kernel, fitted on rule/obsrel pairs)
Method check: the same from the k20 anchor predicts the coupled rule (flood_v3) and k142 runs.
Scores (Jan-May, local days): La Capilla KGE (score5 form) per season and role means; release KGE, 7-day KGE, level
RMSE, spill hit / false share vs CELEC (core.season_scores).
    python -I screen.py            -> screen_seasons.csv, screen_summary.csv (and screen_check.csv)
Fitted variants (fit_cap.py -> fits_cap.json) are added when the file exists: '<name>' = fit on all 14 seasons,
'<name>_ho' = each season with the fold that held it out.
"""
import json, os, sys
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
C5 = os.path.dirname(D); sys.path.insert(0, C5)
import core as C, rule_mirror as M, asym as A, capilla as K
from verify_mirror import read_rule
from score5 import local_daily
from score5_lower import capilla as cap_raw

V = f"{C5}/validation_dds3"
YRS = list(range(2017, 2027)); CAL = {2019, 2021, 2023, 2025}; VALY = [2017, 2018, 2020, 2022, 2024]
BAR = dict(val=0.44, d2018=0.205 - 0.05, d2022=0.542 - 0.05)
P20, _ = read_rule(f"{D}/reservoir_rule_refit.txt")
P142, _ = read_rule(f"{D}/reservoir_rule_refit_k142.txt")
PV3 = M.v3_params()
CAPS = [344.0, 375.0, 410.0]


def base_variants():
    v = {"k20": dict(P20)}
    for c in CAPS: v[f"k20_cap{c:.0f}"] = dict(P20, rmax=c)
    for ku in (20.0, 50.0):
        a = {kk: vv for kk, vv in P20.items() if kk != "k"}; a.update(k_up=ku, k_down=0.0)
        v[f"asym_u{ku:.0f}"] = a
        for c in CAPS: v[f"asym_u{ku:.0f}_cap{c:.0f}"] = dict(a, rmax=c)
    return v


def utc_inflow(d):
    L = pd.read_csv(f"{d}/lake_hourly.csv", index_col=0, parse_dates=True)
    Ld = L.resample("D").mean(); Ld = Ld[L.inflow.resample("D").count() >= 20]
    return Ld


class Season:
    def __init__(self, y, cel, oc):
        self.y = y; d = f"{V}/it010_0_k20/y{y}"
        self.Ld = utc_inflow(d); self.q = self.Ld.inflow.values + M.BABA[self.Ld.index.month.values - 1]
        dl = pd.read_csv(f"{d}/daily.csv", index_col=0, parse_dates=True)
        self.dl = dl; self.cap = local_daily(cap_raw(d)).rename("cap")
        self.R0, self.H0, _, _ = A.run(P20, self.Ld.index, self.q, M.S0_CLIM)
        self.cel = cel; self.oc = oc
        self.rule_cap = local_daily(cap_raw(f"{V}/it010_0_rule/y{y}"))
        self.k142_cap = local_daily(cap_raw(f"{V}/it010_0_k142/y{y}")) if os.path.exists(f"{V}/it010_0_k142/y{y}") else None

    def to_local(self, x_utc):
        s = pd.Series(x_utc, self.Ld.index).asfreq("D").interpolate(limit_area="inside")
        nxt = s.shift(-1).fillna(s)
        return (19 / 24 * s + 5 / 24 * nxt).reindex(self.dl.index).fillna(0.0)

    def variant(self, p):
        R, H, SP, FL = A.run(p, self.Ld.index, self.q, M.S0_CLIM)
        dR = self.to_local(R - self.R0); dH = self.to_local(H - self.H0)
        rel = self.dl.sim_release + dR; lev = self.dl.sim_level + dH
        capv = (self.cap + pd.Series(K.lagmat(dR.reindex(self.cap.index).fillna(0.0).values) @ WK,
                                     self.cap.index).fillna(0.0))
        sp = pd.Series(C.spill_sim(R, FL), self.Ld.index).reindex(self.dl.index).fillna(0).astype(np.int8)
        a, b = f"{self.y}-01-01", f"{self.y}-05-31"
        o = self.cel.reindex(self.dl.index)
        t = pd.DataFrame({"rel_sim": rel, "lev_sim": lev, "spill_sim": sp, "rel_obs": o.rel, "lev_obs": o.lev,
                          "spill_obs": o.spill_obs.fillna(0).astype(np.int8)}).loc[:b].dropna()
        sc = C.season_scores(t, "Jan-May")
        mon = t.loc[a:b].rel_sim.groupby(t.loc[a:b].index.month).mean()
        return dict(cap_kge=K.kge(self.oc, capv, a, b), rel_kge=sc["rel_kge"], rel7_kge=sc["rel7_kge"],
                    lev_rmse=sc["lev_rmse"], lev_bias=sc["lev_bias"], spill_hit=sc["spill_hit_rate"],
                    spill_far=sc["spill_far"], spill_days=sc["spill_days_sim"], rel_max=float(t.loc[a:b].rel_sim.max()),
                    **{f"rel_m{m}": float(mon.get(m, np.nan)) for m in range(1, 6)})


def summarize(S):
    rows = []
    for v, g in S.groupby("variant", sort=False):
        g = g.set_index("year")
        r = dict(variant=v, val_mean=g.loc[VALY, "cap_kge"].mean(), cal_mean=g.loc[sorted(CAL), "cap_kge"].mean(),
                 all10=g.cap_kge.mean(), y2018=g.loc[2018, "cap_kge"], y2022=g.loc[2022, "cap_kge"],
                 y2026=g.loc[2026, "cap_kge"], rel_kge=g.rel_kge.mean(), rel7_kge=g.rel7_kge.mean(),
                 lev_rmse=g.lev_rmse.mean(), spill_hit=g.spill_hit.mean(), spill_far=g.spill_far.mean())
        r["pass_val"] = r["val_mean"] >= BAR["val"]; r["pass_2018"] = r["y2018"] >= BAR["d2018"]
        r["pass_2022"] = r["y2022"] >= BAR["d2022"]
        r["margin"] = min(r["val_mean"] - BAR["val"], r["y2018"] - BAR["d2018"], r["y2022"] - BAR["d2022"])
        r["passes"] = r["pass_val"] and r["pass_2018"] and r["pass_2022"]
        rows.append(r)
    return pd.DataFrame(rows)


WK = None


def main():
    global WK
    WK, r2 = K.fit_kernel(); print("kernel", WK.round(3), "R2", round(r2, 3))
    cel = C.load("ops"); oc = K.obs_cap()
    seasons = {y: Season(y, cel, oc) for y in YRS}
    # inflow independent of the rule?
    chk = []
    for y in YRS:
        s = seasons[y]
        L2 = utc_inflow(f"{V}/it010_0_k142/y{y}").inflow.reindex(s.Ld.index)
        chk_row = dict(year=y, inflow_maxdiff_k20_k142=float((L2 - s.Ld.inflow).abs().max()))
        # method check: predict the coupled rule and k142 runs from the k20 anchor
        a, b = f"{y}-01-01", f"{y}-05-31"
        for name, p, act in (("rule", PV3, s.rule_cap), ("k142", P142, s.k142_cap)):
            chk_row[f"{name}_est"] = s.variant(p)["cap_kge"]
            chk_row[f"{name}_actual"] = K.kge(oc, act, a, b)
        chk_row["k20_actual"] = K.kge(oc, s.cap, a, b)
        chk.append(chk_row)
    chk = pd.DataFrame(chk); chk.round(4).to_csv(f"{D}/screen_check.csv", index=False)
    print(chk.round(3).to_string(index=False))
    for n in ("rule", "k142"):
        e = chk[f"{n}_est"] - chk[f"{n}_actual"]
        print(f"method check {n}: max |est-actual| {e.abs().max():.3f}, val mean est "
              f"{chk.set_index('year').loc[VALY, n + '_est'].mean():.3f} actual {chk.set_index('year').loc[VALY, n + '_actual'].mean():.3f}")

    variants = base_variants(); ho = {}
    if os.path.exists(f"{D}/fits_cap.json"):
        for f in json.load(open(f"{D}/fits_cap.json")):
            if f["held"] == "all": variants[f["variant"]] = f["params"]
            else: ho.setdefault(f["variant"] + "_ho", {})[int(f["held"])] = f["params"]
    rows = []
    for y in YRS:
        s = seasons[y]
        rows.append(dict(variant="rule (coupled)", year=y, cap_kge=K.kge(oc, s.rule_cap, f"{y}-01-01", f"{y}-05-31")))
        for v, p in variants.items(): rows.append(dict(variant=v, year=y, **s.variant(p)))
        for v, pp in ho.items():
            if y in pp: rows.append(dict(variant=v, year=y, **s.variant(pp[y])))
    S = pd.DataFrame(rows); S.round(4).to_csv(f"{D}/screen_seasons.csv", index=False)
    T = summarize(S); T.round(4).to_csv(f"{D}/screen_summary.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.max_rows", 400):
        print(T.round(3).to_string(index=False))
        print(S.pivot(index="variant", columns="year", values="cap_kge").reindex(T.variant).round(3).to_string())


if __name__ == "__main__":
    main()
