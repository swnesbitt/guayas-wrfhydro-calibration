"""Tables + figure for the calib5 dds3 validation (validate.py runs).  Read-only on the runs; writes into validation_dds3/.
    python -I analyze.py   -> table_lacapilla.csv, table_seasons.md, kge_bars.png, lacapilla_2017_2026.png
Metrics: score5.metrics (KGE 2012 with gamma = CV ratio, as the calibration objective), Ecuador local days (UTC-5).
Sets: it010_0 rule / obsrel (dds3 best), it006_2 rule (archived rule-release stage-2 best), calib6 rule (RRI-style
calibration on 2002/2003 GRDC, Deffi's rain), and RRI itself (operational RRI = Deffi's configuration, CHIRPS v3 rain,
flood_v3 rule; rri/hindcast tables + the 2016-17 validation run) where its years exist.
2026-12-01 (calib5/dam_refit): + it010_0_k20 / it010_0_k142 = it010_0 with the refit flood_v4 rule on build rri4
(run_season5d.sh); + reservoir level skill vs CELEC (lev_rmse, lev_bias, lev_r, Jan-May, local days) and the 1-Jan level
for every set with daily.csv; + table_pivot.csv (Jan-May La Capilla KGE, sets x seasons).
2026-12-01 (dam_refit/SCREEN.md): + it010_0_v4cap = flood_v4 k20 parameters with rmax 410, k_up 50, k_down 0 (rri4 rebuilt).
"""
import json, math, os, sys
import numpy as np, pandas as pd
C5 = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5"; V = f"{C5}/validation_dds3"
sys.path.insert(0, C5)
from score5 import CELEC, local_daily, metrics          # noqa: E402
from score5_lower import capilla                       # noqa: E402
HC = "/data/elnino-ec/a/snesbitt/rri/hindcast"
YEARS = ["2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025", "2026"]
ROLE = {y: v["role"] for y, v in json.load(open(f"{V}/years5_val.json")).items()}
CAL = {"2019", "2021", "2023", "2025"}
SRC = {  # set -> function(year) -> run dir
    "it010_0_rule": lambda y: f"{V}/it010_0_rule/y{y}",
    "it010_0_obsrel": lambda y: f"{C5}/evals3/it010_0/y{y}" if y in CAL else f"{V}/it010_0_obsrel/y{y}",
    "it006_2_rule": lambda y: f"{C5}/archive_stage2_rule_20261130/evals2/it006_2/y{y}" if y in CAL else f"{V}/it006_2_rule/y{y}",
    "calib6_rule": lambda y: f"{V}/calib6_rule/y{y}",
    "it010_0_k20": lambda y: f"{V}/it010_0_k20/y{y}",
    "it010_0_k142": lambda y: f"{V}/it010_0_k142/y{y}",
    "it010_0_v4cap": lambda y: f"{V}/it010_0_v4cap/y{y}",
    "r5_rule": lambda y: f"{V}/r5_rule/y{y}",       # 2026-12-04: production round-5 (calib4 full_pd_c4r5)
    "r5_v4cap": lambda y: f"{V}/r5_v4cap/y{y}",
}
LABEL = {"it010_0_rule": "it010_0, rule release", "it010_0_obsrel": "it010_0, observed release",
         "it006_2_rule": "it006_2 (old stage 2), rule", "calib6_rule": "calib6 (RRI-style calib), rule",
         "RRI": "RRI (Deffi's config, CHIRPS)", "it010_0_k20": "it010_0, flood_v4 k=20",
         "it010_0_k142": "it010_0, flood_v4 k=142", "it010_0_v4cap": "it010_0, flood_v4 cap 410 / k_up 50",
         "r5_rule": "round 5 (production), rule release", "r5_v4cap": "round 5 (production), v4cap"}
COL = {"it010_0_rule": "#2a78d6", "it010_0_k20": "#7b3fb8", "it010_0_v4cap": "#008080", "it010_0_k142": "#9c9a94", "it010_0_obsrel": "#eb6834",
       "it006_2_rule": "#1baf7a", "calib6_rule": "#eda100", "RRI": "#e87ba4", "r5_rule": "#5a5a5a", "r5_v4cap": "#b8471f"}


def windows(y):
    if y == "2017": return [("Jan-May", "2017-01-01", "2017-05-31"), ("30Nov-30May", "2016-11-30", "2017-05-30")]
    if y == "2026": return [("Jan-May", "2026-01-01", "2026-05-31"), ("Jan-3Nov", "2026-01-01", "2026-11-03")]
    return [("Jan-May", f"{y}-01-01", f"{y}-05-31")]


def kge09(o, s):
    r = np.corrcoef(o, s)[0, 1]; a = s.std() / o.std(); b = s.mean() / o.mean()
    return 1 - math.sqrt((r - 1) ** 2 + (a - 1) ** 2 + (b - 1) ** 2)


def rri_series():
    t = pd.read_csv(f"{HC}/out/tables/daily_discharge_points.csv", index_col=0, parse_dates=True)["LaCapilla_qmean"]
    v = pd.read_csv(f"{HC}/validation/lacapilla_celec.csv", index_col=0, parse_dates=True)["sim"]
    return pd.concat([v, t[~t.index.isin(v.index)]]).sort_index()


def main():
    cel = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date")
    obs = cel["Q_lacapilla"]; nat_obs = (cel.inflow - cel.transfer_from_baba.fillna(0)).clip(lower=0)
    rows, series = [], {}
    for name, f in SRC.items():
        for y in YEARS:
            d = f(y)
            if not (os.path.exists(f"{d}/status") and open(f"{d}/status").read().strip() == "done"): continue
            sim = local_daily(capilla(d)); series[(name, y)] = sim
            dl = pd.read_csv(f"{d}/daily.csv", index_col=0, parse_dates=True) if os.path.exists(f"{d}/daily.csv") else None
            for w, a, b in windows(y):
                j = pd.concat([obs.rename("o"), sim.rename("s")], axis=1).loc[a:b].dropna()
                m = metrics(j.o, j.s)
                row = dict(set=name, year=y, role=ROLE[y], window=w, n=m["n"], kge=m["kge"], r=m["r"], bias=m["bias"],
                           gamma=m["gamma"], nse=m["nse"], peak_ratio=m["peak_ratio"], max_obs=m["max_obs"],
                           max_sim=m["max_sim"], max_ratio=round(m["max_sim"] / m["max_obs"], 3),
                           kge2009=round(kge09(j.o.values, j.s.values), 4), objective=m["objective"])
                if dl is not None:
                    nn = dl[["obs", "sim"]].loc[a:b].dropna()
                    if len(nn) > 30: row["nat_kge"] = metrics(nn.obs, nn.sim)["kge"]; row["nat_bias"] = metrics(nn.obs, nn.sim)["bias"]
                    rr = dl[["obs_release", "sim_release"]].loc[a:b].dropna()
                    if len(rr) > 30:
                        mr = metrics(rr.obs_release, rr.sim_release)
                        row.update(rel_kge=mr["kge"], rel_r=mr["r"], rel_bias=mr["bias"], rel_mean_obs=mr["mean_obs"],
                                   rel_mean_sim=mr["mean_sim"])
                    ll = dl[["obs_level", "sim_level"]].loc[a:b].dropna() if "sim_level" in dl else []
                    if len(ll) > 30:
                        dh = ll.sim_level - ll.obs_level
                        row.update(lev_rmse=round(float(np.sqrt((dh ** 2).mean())), 3), lev_bias=round(float(dh.mean()), 3),
                                   lev_r=round(float(np.corrcoef(ll.obs_level, ll.sim_level)[0, 1]), 3),
                                   lev_jan1_sim=round(float(ll.sim_level.iloc[0]), 2),
                                   lev_jan1_obs=round(float(ll.obs_level.iloc[0]), 2))
                    if "sim_level" in dl and w == "Jan-May":
                        row["max_level_sim"] = round(float(dl.sim_level.loc[:b].max()), 2)
                        row["max_level_obs"] = round(float(dl.obs_level.loc[:b].max()), 2)
                rows.append(row)
    rri = rri_series()
    for y in YEARS:
        for w, a, b in windows(y):
            j = pd.concat([obs.rename("o"), rri.rename("s")], axis=1).loc[a:b].dropna()
            if len(j) < 0.9 * obs.loc[a:b].notna().sum() or len(j) < 30: continue
            m = metrics(j.o, j.s)
            rows.append(dict(set="RRI", year=y, role=ROLE[y], window=w, n=m["n"], kge=m["kge"], r=m["r"], bias=m["bias"],
                             gamma=m["gamma"], nse=m["nse"], peak_ratio=m["peak_ratio"], max_obs=m["max_obs"],
                             max_sim=m["max_sim"], max_ratio=round(m["max_sim"] / m["max_obs"], 3),
                             kge2009=round(kge09(j.o.values, j.s.values), 4), objective=m["objective"]))
            series[("RRI", y)] = rri.loc[a:b]
    T = pd.DataFrame(rows); T.to_csv(f"{V}/table_lacapilla.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_rows", 500, "display.max_columns", 40):
        print(T.to_string(index=False))
    # per-set summaries (Jan-May only)
    J = T[T.window == "Jan-May"]
    S = J.groupby(["set", "role"])[["kge", "r", "bias", "gamma", "nse", "peak_ratio", "nat_kge", "rel_kge", "lev_rmse",
                                     "lev_bias"]].mean().round(3)
    print(S.to_string()); S.to_csv(f"{V}/summary_by_role.csv")
    P = J.pivot(index="year", columns="set", values="kge").round(3)
    P = P[[c for c in list(SRC) + ["RRI"] if c in P.columns]]; P.insert(0, "role", [ROLE[y] for y in P.index])
    P.to_csv(f"{V}/table_pivot.csv"); print(P.to_string())
    figures(T, series, obs)


def figures(T, series, obs):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    # 1. hydrographs
    fig, ax = plt.subplots(2, 1, figsize=(11, 7.5), constrained_layout=True)
    for k, (y, a, b) in enumerate((("2017", "2016-11-30", "2017-05-31"), ("2026", "2025-11-01", "2026-11-03"))):
        x = ax[k]; o = obs.loc[a:b]
        x.plot(o.index, o.values, color="#0b0b0b", lw=2, label="CELEC observed")
        for s in ("it010_0_rule", "it010_0_k20", "it010_0_v4cap", "it010_0_obsrel", "RRI"):
            if (s, y) in series:
                q = series[(s, y)].loc[a:b]
                x.plot(q.index, q.values, color=COL[s], lw=1.6, label=LABEL[s], alpha=0.95)
        x.set_ylabel("La Capilla Q (m³/s)"); x.grid(axis="y", color="#e4e3df", lw=0.8)
        ttl = []
        for s in ("it010_0_rule", "it010_0_k20", "it010_0_v4cap", "it010_0_obsrel", "RRI"):
            r = T[(T.set == s) & (T.year == y) & (T.window == "Jan-May")]
            if len(r): ttl.append(f"{LABEL[s].split(',')[0] if s == 'RRI' else LABEL[s]}: KGE {r.kge.iloc[0]:.2f}")
        x.set_title(f"{y} ({'validation' if y == '2017' else 'test'}) — Jan–May " + " | ".join(ttl), loc="left", fontsize=10)
        x.legend(loc="upper left", frameon=False, fontsize=9)
    fig.savefig(f"{V}/lacapilla_2017_2026.png", dpi=150); plt.close(fig)
    # 2. per-season KGE bars (Jan-May)
    J = T[T.window == "Jan-May"]; sets = [s for s in COL if s in set(J.set)]
    fig, x = plt.subplots(figsize=(13, 5.0), constrained_layout=True); w = 0.84 / len(sets)
    for i, s in enumerate(sets):
        vals = [J[(J.set == s) & (J.year == y)].kge.iloc[0] if len(J[(J.set == s) & (J.year == y)]) else np.nan for y in YEARS]
        x.bar(np.arange(len(YEARS)) + (i - (len(sets) - 1) / 2) * w, np.clip(vals, -1, None), w * 0.92, color=COL[s],
              label=LABEL[s])
    x.axhline(0, color="#52514e", lw=0.8)
    x.set_xticks(range(len(YEARS)), [f"{y}\n{ROLE[y]}" for y in YEARS])
    x.set_ylabel("La Capilla KGE (Jan–May, local days)"); x.set_ylim(-1, 1); x.grid(axis="y", color="#e4e3df", lw=0.8)
    x.legend(ncol=4, frameon=False, fontsize=8.5, loc="lower left")
    x.set_title("Bars clipped at −1. RRI shown only for years its hindcast has finished.", loc="left", fontsize=9,
                color="#52514e")
    fig.savefig(f"{V}/kge_bars.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()
