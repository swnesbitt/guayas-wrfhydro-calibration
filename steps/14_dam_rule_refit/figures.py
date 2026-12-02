"""Figures for RESULTS.md.   python -I figures.py NEW_VARIANT
  fig_level_release.png  level and 7-day release, CELEC vs current rule vs refit (held-out, observed forcing,
                         1-Oct climatological start), a dry/poor-rule year and a wet year
  fig_skill_bars.png     per-season held-out skill: Jan-May release KGE, level RMSE, La Capilla KGE estimate
  fig_tradeoff.png       level response k: observed-forcing skill vs La Capilla estimate under the model's inflow
"""
import os, pickle, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
NEW = sys.argv[1]
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
COL = {"obs": INK, "v3": "#2a78d6", "new": "#eb6834", "v4clim": "#1baf7a"}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def level_release(S):
    sA = S["sA"]
    fig, ax = plt.subplots(2, 2, figsize=(12, 6.8), sharex="col", constrained_layout=True)
    for c, (y, lab) in enumerate(((2020, "2020: dry, current rule r = 0.43 (Jan-May)"),
                                  (2023, "2023: wet, reservoir full, 108 spill days"))):
        o = sA[("v3", y, "clim")]; n = sA[(NEW, y, "clim")]
        x = ax[0, c]
        x.plot(o.index, o.lev_obs, color=COL["obs"], lw=2, label="CELEC")
        x.plot(o.index, o.lev_sim, color=COL["v3"], lw=1.5, label="current rule (flood_v3)")
        x.plot(n.index, n.lev_sim, color=COL["new"], lw=1.5, label=f"refit ({NEW}, held out)")
        x.axhline(85, color=MUTED, lw=0.8, ls="--"); x.text(o.index[3], 85.15, "capacity 85 m", color=MUTED, fontsize=8)
        x.set_ylabel("Reservoir level (m)"); x.set_title(lab, loc="left", fontsize=10); x.grid(axis="y", color=GRID)
        x = ax[1, c]
        r7 = lambda s: s.rolling(7, center=True, min_periods=1).mean()
        x.plot(o.index, o.rel_obs, color="#b8b7b2", lw=0.7, label="CELEC daily")
        x.plot(o.index, r7(o.rel_obs), color=COL["obs"], lw=2, label="CELEC 7-day")
        x.plot(o.index, r7(o.rel_sim), color=COL["v3"], lw=1.5, label="current rule 7-day")
        x.plot(n.index, r7(n.rel_sim), color=COL["new"], lw=1.5, label="refit 7-day")
        sp = o.index[o.spill_obs == 1]
        x.plot(sp, np.full(len(sp), 5.0), "|", color=COL["obs"], ms=6)
        sn = n.index[n.spill_sim == 1]; x.plot(sn, np.full(len(sn), 30.0), "|", color=COL["new"], ms=6)
        so = o.index[o.spill_sim == 1]; x.plot(so, np.full(len(so), 55.0), "|", color=COL["v3"], ms=6)
        x.set_ylabel("Dam release to river (m³/s)"); x.grid(axis="y", color=GRID); x.set_ylim(bottom=0)
        if c == 0:
            ax[0, 0].legend(frameon=False, fontsize=8, loc="lower right")
            x.legend(frameon=False, fontsize=8, loc="upper left")
    fig.text(0.01, -0.02, "Ticks at the bottom: spill days (CELEC black, refit orange, current blue). Observed natural inflow + "
             "Baba climatology, start 1 Oct at the validation's climatological storage.", fontsize=8, color=MUTED)
    fig.savefig(f"{D}/fig_level_release.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def bars():
    A = pd.read_csv(f"{D}/heldout_obsforced.csv"); B = pd.read_csv(f"{D}/heldout_simforced.csv")
    A = A[(A.init == "clim") & (A.window == "Jan-May")]; B = B[B.start == "spin"]
    fig, ax = plt.subplots(3, 1, figsize=(12, 9), constrained_layout=True)
    yrs = sorted(A.year.unique()); w = 0.38
    for i, (v, lab) in enumerate((("v3", "current rule"), (NEW, f"refit {NEW}"))):
        u = A[A.variant == v].set_index("year").reindex(yrs)
        col = COL["v3"] if v == "v3" else COL["new"]
        ax[0].bar(np.arange(len(yrs)) + (i - 0.5) * w, u.rel_kge.clip(-1), w * 0.92, color=col, label=lab)
        ax[1].bar(np.arange(len(yrs)) + (i - 0.5) * w, u.lev_rmse, w * 0.92, color=col, label=lab)
    for x, yl in ((ax[0], "Release KGE, Jan-May daily"), (ax[1], "Level RMSE, Jan-May (m)")):
        x.set_xticks(range(len(yrs)), [str(y) for y in yrs]); x.set_ylabel(yl); x.grid(axis="y", color=GRID)
        for k, y in enumerate(yrs):
            if y in (2017, 2019, 2023, 2025): x.get_xticklabels()[k].set_color("#1f5fa8")
            if y in (2018, 2020, 2024): x.get_xticklabels()[k].set_color("#b5452a")
    ax[0].axhline(0, color=MUTED, lw=0.8); ax[0].legend(frameon=False, fontsize=9, ncol=2, loc="lower left")
    ax[0].set_title("Held-out (leave-one-year-out), observed natural inflow. Blue labels: wet/full years; red: poor-rule "
                    "years.", loc="left", fontsize=9, color=MUTED)
    yrs2 = sorted(B.year.unique()); x = ax[2]; w = 0.27
    u0 = B[B.variant == "v3"].set_index("year").reindex(yrs2); u1 = B[B.variant == NEW].set_index("year").reindex(yrs2)
    x.bar(np.arange(len(yrs2)) - w, u0.cap_kge_rule_actual, w * 0.92, color=COL["v3"], label="current rule (WRF-Hydro run)")
    x.bar(np.arange(len(yrs2)), u1.cap_kge_est, w * 0.92, color=COL["new"], label=f"refit {NEW} (estimate)")
    obsrel = pd.read_csv(f"{D}/../validation_dds3/table_lacapilla.csv")
    obsrel = obsrel[(obsrel.set == "it010_0_obsrel") & (obsrel.window == "Jan-May")].set_index("year").kge.reindex(yrs2)
    x.bar(np.arange(len(yrs2)) + w, obsrel.values, w * 0.92, color="#b8b7b2", label="CELEC observed release (WRF-Hydro run)")
    x.set_xticks(range(len(yrs2)), [str(y) for y in yrs2]); x.set_ylabel("La Capilla KGE, Jan-May")
    x.grid(axis="y", color=GRID); x.axhline(0, color=MUTED, lw=0.8); x.legend(frameon=False, fontsize=9, ncol=3, loc="lower left")
    x.set_ylim(-0.2, 1)
    x.set_title("it010_0 parameters, model natural inflow; refit release routed onto the rule run with the lag kernel "
                "(capilla.py) - an estimate, not a WRF-Hydro run.", loc="left", fontsize=9, color=MUTED)
    fig.savefig(f"{D}/fig_skill_bars.png", dpi=150); plt.close(fig)


def tradeoff():
    A = pd.read_csv(f"{D}/heldout_obsforced.csv"); B = pd.read_csv(f"{D}/heldout_simforced.csv")
    A = A[(A.init == "clim") & (A.window == "Jan-May")].groupby("variant")[["rel_kge", "lev_rmse"]].mean()
    B = B[B.start == "spin"].groupby("variant").cap_kge_est.mean()
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), constrained_layout=True)
    for v in A.index:
        if v not in B.index: continue
        col = COL["new"] if v == NEW else (COL["v3"] if v == "v3" else MUTED)
        split = "_kw" in v
        if split: col = "#b8b7b2"
        for x, m in ((ax[0], "rel_kge"), (ax[1], "lev_rmse")):
            x.scatter(A.loc[v, m], B[v], color=col, s=30, zorder=3)
            if not split:
                x.annotate(v.replace("v4clim_", "").replace("v4clim", "k142"), (A.loc[v, m], B[v]), fontsize=8,
                           color=col, xytext=(3, 3), textcoords="offset points")
    ax[0].set_xlabel("Held-out release KGE, Jan-May (observed inflow)")
    ax[1].set_xlabel("Held-out level RMSE, Jan-May (m, observed inflow)")
    for x in ax:
        x.set_ylabel("La Capilla KGE estimate (model inflow)"); x.grid(color=GRID)
    fig.text(0.01, -0.03, "Labels: kN = level response N m3/s per m with climatological targets (k142 = fitted), "
             "v4 = fitted targets, v3 = current rule. Gray unlabeled: wet-season/dry-season split k.", fontsize=8,
             color=MUTED)
    ax[0].set_title("Strong level tracking fits CELEC but amplifies the model's late wet-season inflow",
                    loc="left", fontsize=9, color=MUTED)
    fig.savefig(f"{D}/fig_tradeoff.png", dpi=150, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    S = pickle.load(open(f"{D}/eval_series.pkl", "rb"))
    level_release(S); bars(); tradeoff()
