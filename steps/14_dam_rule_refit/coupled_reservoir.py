"""Reservoir skill of the COUPLED WRF-Hydro validation runs (calib5/validation_dds3), 2026-12-01.
Sets: it010_0_rule (flood_v3, rri2), it010_0_k20 / it010_0_k142 (flood_v4, rri4), it010_0_obsrel (CELEC release
imposed: level only).  Jan-May, Ecuador local days, from each run's daily.csv (score5.py), vs CELEC (read in place).
  release: daily KGE / r / bias, 7-day KGE (core.metrics = score5 form);   level: RMSE, bias, r, 1-Jan level, max;
  spill days: CELEC = release_river - turbined > 10 m3/s; model = the run's own flood term
  cs * (h_prev - hs) > 10 m3/s (h_prev = previous local day's end level, the rule's start-of-day level to within 5 h)
  or level at capacity (>= 84.99 m, overflow) or release > 410 m3/s; hit rate / false-spill share within +-3 days
  as core.season_scores.  Spill-onset dates: first CELEC and first model spill day of the season.
Mirror check (k20 / k142 / v4cap (2026-12-01, asym.py), lake_hourly.csv kept by run_season5d.sh): rule_mirror driven by the run's own UTC-daily
lake inflow + Baba climatology from the run start (1 Oct, S0_clim) vs the coupled UTC-daily release.
    python -I coupled_reservoir.py  -> coupled_reservoir.csv, coupled_mirror_check.csv, fig_coupled_level.png
"""
import os, sys
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import core, rule_mirror as M, asym as A
from verify_asym import read_rule as read_rule_asym
V = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5/validation_dds3"
YEARS = [str(y) for y in range(2017, 2027)]
SETS = ["it010_0_rule", "it010_0_k20", "it010_0_k142", "it010_0_v4cap", "it010_0_obsrel"]
CAL = {"2019", "2021", "2023", "2025"}
S0 = 1830838667.0


def rundir(s, y):
    if s == "it010_0_obsrel" and y in CAL: return f"{V}/../evals3/it010_0/y{y}"
    return f"{V}/{s}/y{y}"


def done(d): return os.path.exists(f"{d}/status") and open(f"{d}/status").read().strip() == "done"


def main():
    cel = core.load()
    rows, mrows, lev = [], [], {}
    for s in SETS:
        for y in YEARS:
            d = rundir(s, y)
            if not done(d): continue
            dl = pd.read_csv(f"{d}/daily.csv", index_col=0, parse_dates=True)
            dl = dl.loc[f"{y}-01-01":f"{y}-05-31"]
            t = pd.DataFrame({"rel_sim": dl.sim_release, "lev_sim": dl.sim_level, "rel_obs": dl.obs_release,
                              "lev_obs": dl.obs_level, "spill_obs": cel.spill_obs.reindex(dl.index).fillna(0)}).dropna()
            p, _ = read_rule_asym(f"{d}/reservoir_rule.txt")     # (2026-12-01) also level_response_below
            hprev = t.lev_sim.shift(1).fillna(t.lev_sim.iloc[0])
            fl = p["cs"] * (hprev - p["hs"]).clip(lower=0)
            t["spill_sim"] = ((fl > 10) | (t.lev_sim >= 84.99) | (t.rel_sim > core.QTURB)).astype(np.int8)
            sc = core.season_scores(t, "Jan-May")
            if s == "it010_0_obsrel":
                for k in ("rel_kge", "rel_r", "rel_bias", "rel7_kge", "rel7_r", "spill_days_sim", "spill_hit_rate",
                          "spill_far"): sc[k] = np.nan
                t["spill_sim"] = 0
            so = t.index[t.spill_obs == 1]; ss = t.index[t.spill_sim == 1]
            dh = t.lev_sim - t.lev_obs
            sc.update(set=s, year=y, lev_r=float(np.corrcoef(t.lev_obs, t.lev_sim)[0, 1]),
                      lev_jan1_sim=float(t.lev_sim.iloc[0]), lev_jan1_obs=float(t.lev_obs.iloc[0]),
                      lev_rmse_janmar=float(np.sqrt((dh.loc[:f"{y}-03-31"] ** 2).mean())),
                      spill_onset_obs=str(so[0].date()) if len(so) else "", spill_onset_sim=str(ss[0].date()) if len(ss) else "",
                      rel_mean_sim=float(t.rel_sim.mean()), rel_mean_obs=float(t.rel_obs.mean()))
            rows.append(sc); lev[(s, y)] = t[["lev_sim", "lev_obs"]]
            if os.path.exists(f"{d}/lake_hourly.csv"):          # mirror consistency check (rri4 runs)
                L = pd.read_csv(f"{d}/lake_hourly.csv", index_col=0, parse_dates=True)
                Ld = L.resample("D").mean()                     # UTC days (the rule's clock)
                Ld = Ld[L.inflow.resample("D").count() >= 20]
                q = Ld.inflow.values + M.BABA[Ld.index.month.values - 1]
                R, H, SP, FL = A.run(p, Ld.index, q, S0)
                j = pd.DataFrame({"cpl": Ld.outflow.values, "mir": R}, index=Ld.index).iloc[1:]
                mrows.append(dict(set=s, year=y, n=len(j), r=float(np.corrcoef(j.cpl, j.mir)[0, 1]),
                                  mean_diff=float((j.mir - j.cpl).mean()), max_abs_diff=float((j.mir - j.cpl).abs().max()),
                                  lev_end_cpl=float(L.elev.iloc[-1]), lev_end_mir=float(H[-1]),
                                  janmay_spill_days_mirror=int(((pd.Series(FL, Ld.index) > 10) |
                                                                (pd.Series(R, Ld.index) > core.QTURB)).loc[f"{y}-01-01":f"{y}-05-31"].sum())))
    T = pd.DataFrame(rows)
    cols = ["set", "year", "rel_kge", "rel_r", "rel_bias", "rel7_kge", "rel_mean_sim", "rel_mean_obs", "lev_rmse",
            "lev_rmse_janmar", "lev_bias", "lev_r", "lev_jan1_sim", "lev_jan1_obs", "lev_max_sim", "lev_max_obs",
            "cap_days_sim", "spill_days_obs", "spill_days_sim", "spill_hit_rate", "spill_far", "spill_onset_obs",
            "spill_onset_sim"]
    T = T[cols].round(3); T.to_csv(f"{D}/coupled_reservoir.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.max_rows", 200):
        print(T.to_string(index=False))
        print(T.groupby("set")[["rel_kge", "rel7_kge", "lev_rmse", "lev_bias", "lev_r", "lev_jan1_sim", "cap_days_sim",
                                "spill_days_sim", "spill_hit_rate", "spill_far"]].mean().round(3).to_string())
        if mrows:
            Mx = pd.DataFrame(mrows).round(4); Mx.to_csv(f"{D}/coupled_mirror_check.csv", index=False); print(Mx.to_string(index=False))
    figure(lev)


def figure(lev):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    col = {"it010_0_rule": "#2a78d6", "it010_0_k20": "#7b3fb8", "it010_0_k142": "#9c9a94", "it010_0_v4cap": "#008080"}
    lab = {"it010_0_rule": "flood_v3 rule", "it010_0_k20": "flood_v4 k=20", "it010_0_k142": "flood_v4 k=142",
           "it010_0_v4cap": "v4cap (rmax 410, k_up 50, k_down 0)"}
    fig, ax = plt.subplots(2, 5, figsize=(15, 6), sharey=True, constrained_layout=True)
    for i, y in enumerate(YEARS):
        x = ax.flat[i]; got = False
        for s in col:
            if (s, y) in lev:
                t = lev[(s, y)]
                if not got: x.plot(t.index, t.lev_obs, color="#0b0b0b", lw=1.8, label="CELEC"); got = True
                x.plot(t.index, t.lev_sim, color=col[s], lw=1.3, label=lab[s])
        x.axhline(85.0, color="#c0bfba", lw=0.8, ls="--")
        x.set_title(y, loc="left"); x.tick_params(axis="x", labelrotation=45, labelsize=7)
        x.grid(axis="y", color="#e4e3df", lw=0.6)
        if i % 5 == 0: x.set_ylabel("Daule-Peripa level (m)")
    ax.flat[0].legend(frameon=False, fontsize=8, loc="lower right")
    fig.suptitle("Coupled WRF-Hydro reservoir level, Jan-May (dashed: 85 m capacity in the rule)", x=0.01, ha="left")
    fig.savefig(f"{D}/fig_coupled_level.png", dpi=140); plt.close(fig)


if __name__ == "__main__":
    main()
