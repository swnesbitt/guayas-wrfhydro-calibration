"""Steps 3-4: held-out evaluation of the LOYO refits (fits.json) and the La Capilla estimate.
  A. observed forcing (natural + Baba clim), each season run with the rule fitted WITHOUT that season;
     init = observed storage ('obs') and the validation's 1-Oct climatology ('clim'); Jan-May and water year.
  B. simulated forcing: it010_0 validation runs' natural inflow (validation_dds3/it010_0_rule/yY/daily.csv, Jan-May
     local days) + Baba clim.  Two starts:  'wrfh' = from the WRF-Hydro run's own 1-Jan level (same state for every
     rule; checks the mirror against WRF-Hydro's release);  'spin' = 1 Oct S0_clim, Oct-Dec observed forcing with the
     rule under test, Jan-May simulated forcing (the state each rule would build itself).
  C. La Capilla estimate (capilla.py) from the B releases.
    python -I evaluate.py -> heldout_obsforced.csv, heldout_simforced.csv, lacapilla_estimate.csv, summary printed
"""
import json, os, sys
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import core as C, rule_mirror as M, capilla as K

VARIANTS = ["v3", "v3refit", "v4clim", "v4"]


def params_for(fits, variant, held):
    if variant == "v3": return M.v3_params()
    for f in fits:
        if f["variant"] == variant and f["held"] == held: return f["params"]
    raise KeyError((variant, held))


def obs_forced(df, fits):
    rows, series = [], {}
    for v in VARIANTS:
        for y in C.YEARS:
            p = params_for(fits, v, y)
            for init in ("obs", "clim"):
                t = C.run_season(df, p, y, init); series[(v, y, init)] = t
                for w in ("Jan-May", "WY"):
                    rows.append(dict(variant=v, year=y, init=init, window=w, **C.season_scores(t, w)))
    return pd.DataFrame(rows), series


def sim_forced(df, fits, wk):
    rows, rel = [], {}
    oc = K.obs_cap()
    for y in K.YRS:
        run = K.load_run("rule", y); j = run.loc[f"{y}-01-01":f"{y}-05-31"].dropna(subset=["sim", "sim_release", "sim_level"])
        qsim = (j.sim + M.BABA[j.index.month.values - 1]).values
        for v in VARIANTS:
            p = params_for(fits, v, y)
            # 'wrfh': start 2 Jan from the WRF-Hydro end-of-1-Jan level, window seeded with 1 Jan
            R, H, SP, FL = M.run(p, j.index[1:], qsim[1:], M.vol(float(j.sim_level.iloc[0])), hist=[qsim[0]])
            rel[(v, y, "wrfh")] = t1 = pd.DataFrame({"rel_sim": R, "lev_sim": H, "spill_sim": C.spill_sim(R, FL)},
                                                   index=j.index[1:])
            # 'spin': Oct-Dec observed forcing from S0_clim, then simulated Jan-May
            a = pd.Timestamp(f"{y - 1}-10-01"); pre = df.loc[a:f"{y - 1}-12-31"]
            days = pre.index.append(j.index); q = np.r_[pre.inflow_tot.values, qsim]
            R2, H2, SP2, FL2 = M.run(p, days, q, M.S0_CLIM)
            rel[(v, y, "spin")] = t2 = pd.DataFrame({"rel_sim": R2, "lev_sim": H2, "spill_sim": C.spill_sim(R2, FL2)},
                                                   index=days).loc[j.index]
            for start, t in (("wrfh", t1), ("spin", t2)):
                o = df.loc[t.index]
                tt = t.assign(rel_obs=o.rel.values, lev_obs=o.lev.values, spill_obs=o.spill_obs.values)
                sc = C.season_scores(tt, "Jan-May")
                cap = K.estimate(y, t.rel_sim, wk)
                sc["cap_kge_est"] = K.kge(oc, cap, f"{y}-01-01", f"{y}-05-31")
                sc["cap_kge_rule_actual"] = K.kge(oc, run.cap, f"{y}-01-01", f"{y}-05-31")
                if v == "v3" and start == "wrfh":
                    sc["mirror_vs_wrfh_rel_r"] = float(np.corrcoef(t.rel_sim, j.sim_release.iloc[1:])[0, 1])
                    sc["mirror_vs_wrfh_rel_maxdiff"] = float((t.rel_sim - j.sim_release.iloc[1:]).abs().max())
                    sc["mirror_vs_wrfh_rel_meandiff"] = float((t.rel_sim - j.sim_release.iloc[1:]).mean())
                rows.append(dict(variant=v, year=y, start=start, **sc))
    return pd.DataFrame(rows), rel


def main():
    global VARIANTS
    fits = json.load(open(f"{D}/fits.json"))
    for extra in ("fits_ksweep.json", "fits_ksplit.json"):
        if os.path.exists(f"{D}/{extra}"):
            ks = json.load(open(f"{D}/{extra}")); fits += ks
            VARIANTS = VARIANTS + list(dict.fromkeys(f["variant"] for f in ks))
    df = C.load("ops")
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    A, sA = obs_forced(df, fits); A.round(4).to_csv(f"{D}/heldout_obsforced.csv", index=False)
    cols = ["rel_kge", "rel_r", "rel_bias", "rel7_kge", "lev_rmse", "lev_bias", "spill_hit_rate", "spill_far",
            "spill_days_sim", "spill_days_obs", "cap_days_sim"]
    for init in ("obs", "clim"):
        for w in ("Jan-May", "WY"):
            u = A[(A.init == init) & (A.window == w)]
            print(f"\n== held-out, observed forcing, init {init}, {w}: means over 14 seasons")
            print(u.groupby("variant")[cols].mean().reindex(VARIANTS).round(3).to_string())
    u = A[(A.init == "clim") & (A.window == "Jan-May")]
    print("\n== per year, init clim, Jan-May: rel_kge / rel7_kge / lev_rmse / spill_hit")
    for val in ("rel_kge", "rel7_kge", "lev_rmse", "spill_hit_rate"):
        print(val); print(u.pivot(index="year", columns="variant", values=val)[VARIANTS].round(2).to_string())
    wk, r2 = K.fit_kernel(); print("\nkernel", wk.round(3), "R2", round(r2, 3))
    B, sB = sim_forced(df, fits, wk); B.round(4).to_csv(f"{D}/heldout_simforced.csv", index=False)
    print("\n== simulated forcing (it010_0 natural inflow), Jan-May")
    print(B[B.variant == "v3"][["year", "start", "mirror_vs_wrfh_rel_r", "mirror_vs_wrfh_rel_maxdiff",
                                 "mirror_vs_wrfh_rel_meandiff"]].dropna().round(3).to_string(index=False))
    for start in ("wrfh", "spin"):
        u = B[B.start == start]
        print(f"\n-- start {start}: means")
        print(u.groupby("variant")[cols + ["cap_kge_est"]].mean().reindex(VARIANTS).round(3).to_string())
        for val in ("rel_kge", "lev_rmse", "cap_kge_est"):
            print(val); print(u.pivot(index="year", columns="variant", values=val)[VARIANTS].round(3).to_string())
    import pickle
    pickle.dump(dict(sA=sA, sB=sB, wk=wk), open(f"{D}/eval_series.pkl", "wb"))


if __name__ == "__main__":
    main()
