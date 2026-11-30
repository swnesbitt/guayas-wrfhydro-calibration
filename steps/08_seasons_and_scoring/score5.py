"""Score one calib5 season run on Daule-Peripa NATURAL inflow (stage 1).
  sim: LAKEOUT 'inflow' of lake 1 = QLAKEI = the routed channel inflow to the reservoir (module_channel_routing.F90:
       QLAKEI = Quc); the rule module adds the Baba transfer climatology only inside its water balance, so this is the
       model's natural inflow (as calib2/benchmark2.py).
  obs: CELEC daule_peripa_daily_celec.csv  inflow - transfer_from_baba (NaN -> 0).  CELEC 'inflow' is the TOTAL
       inflow (equals hydro.parquet dp_inflow_m3s; calib/score.py and Deffi's RRI_2017_case/analyze_2017.py both
       subtract the Baba transfer to get the natural inflow).
  daily = Ecuador local day (UTC-5) mean of complete 24-hour days; window = years5.json score.
  objective (calib/score.py form) = (1 - KGE) + 0.3 |sim/obs volume over the obs top-5% days - 1|
Also records the start state: reservoir storage/level at the first LAKEOUT, the rule-reservoir log line, and the
first LDASOUT SOIL_M vs the domain wrfinput SMOIS.
    python score5.py SEASON_RUN_DIR YEAR   -> score.json, daily.csv in the run dir
"""
import glob, json, os, re, sys
import numpy as np, pandas as pd, netCDF4 as nc
C5 = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5"
CELEC = "/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv"
VC = (4.4492, -473.0146, 11320.0802)   # reservoir_rule.txt vcoef: V (hm3, useful) = a h^2 + b h + c


def local_daily(s):
    k = (s.index - pd.Timedelta(hours=5) - pd.Timedelta(minutes=1)).normalize()   # stamps are hour ends
    g = s.groupby(k); return g.mean()[g.count() >= 24]


def metrics(o, m):
    r = float(np.corrcoef(o, m)[0, 1]); b = float(m.mean() / o.mean())
    g = float((m.std() / m.mean()) / (o.std() / o.mean()))
    kge = 1 - np.sqrt((r - 1) ** 2 + (b - 1) ** 2 + (g - 1) ** 2)
    nse = 1 - float(((m - o) ** 2).sum() / ((o - o.mean()) ** 2).sum())
    top = o >= o.quantile(0.95); peak = float(m[top].sum() / o[top].sum())
    return dict(n=int(len(o)), r=round(r, 4), bias=round(b, 4), gamma=round(g, 4), kge=round(float(kge), 4),
                nse=round(nse, 4), peak_ratio=round(peak, 4), objective=round(float((1 - kge) + 0.3 * abs(peak - 1)), 5),
                mean_obs=round(float(o.mean()), 1), mean_sim=round(float(m.mean()), 1),
                max_obs=round(float(o.max()), 1), max_sim=round(float(m.max()), 1))


def start_state(run):
    out = {}
    fl = sorted(glob.glob(f"{run}/*.LAKEOUT_DOMAIN1"))
    for f in fl[:48]:                                   # the first output precedes the first channel step (LAKEPARM level)
        with nc.Dataset(f) as d:
            h = float(np.asarray(d["water_sfc_elev"][:]).ravel()[0]); q = float(np.asarray(d["outflow"][:]).ravel()[0])
        if q > 0:
            out.update(first_rule_lakeout=os.path.basename(f)[:12], level_m=round(h, 3),
                       storage_from_level_m3=round((VC[0] * h * h + VC[1] * h + VC[2]) * 1e6, -3)); break
    for f in sorted(glob.glob(f"{run}/diag_hydro.*"))[:1] + [f"{run}/model.log"]:
        if os.path.exists(f):
            m = re.search(r"initial storage \(m3\)\s+(\S+)", open(f, errors="ignore").read())
            if m: out["rule_log_initial_storage_m3"] = float(m.group(1)); break
    ld = sorted(glob.glob(f"{run}/*.LDASOUT_DOMAIN*"))
    if ld:
        wi = np.asarray(nc.Dataset(f"{run}/DOMAIN/wrfinput.nc")["SMOIS"][:])[0]
        smx = np.asarray(nc.Dataset(f"{run}/DOMAIN/soil_properties.nc")["smcmax"][:])[0]
        land = smx[0] < 0.999
        with nc.Dataset(ld[0]) as d:
            sm = np.asarray(d["SOIL_M"][:])[0]                 # (y, soil, x)
        out.update(first_ldasout=os.path.basename(ld[0])[:12],
                   ldasout_soil_m_land_mean=[round(float(sm[:, k, :][land].mean()), 4) for k in range(sm.shape[1])],
                   wrfinput_smois_land_mean=[round(float(wi[k][land].mean()), 4) for k in range(wi.shape[0])])
    return out


def main(run, y):
    v = json.load(open(f"{C5}/years5.json"))[y]; p0, p1 = v["score"]
    rows = []
    for f in sorted(glob.glob(f"{run}/*.LAKEOUT_DOMAIN1")):
        t = pd.Timestamp(os.path.basename(f)[:12])
        if t < pd.Timestamp(p0) - pd.Timedelta(days=1) or t > pd.Timestamp(p1) + pd.Timedelta(days=2): continue
        with nc.Dataset(f) as d:
            ids = np.asarray(d["feature_id"][:]) if "feature_id" in d.variables else np.array([1]); i = int(np.nonzero(ids == 1)[0][0]) if (ids == 1).any() else 0
            rows.append((t, float(d["inflow"][i]), float(d["outflow"][i]), float(d["water_sfc_elev"][i])))
    L = pd.DataFrame(rows, columns=["t", "inflow", "outflow", "elev"]).set_index("t").sort_index()
    c = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date")
    obs = (c["inflow"] - c["transfer_from_baba"].fillna(0.0)).clip(lower=0).rename("obs")
    j = pd.concat([obs, local_daily(L.inflow).rename("sim"), local_daily(L.outflow).rename("sim_release"),
                   c["release_river"].rename("obs_release"), c["level_res"].rename("obs_level"),
                   L.elev.groupby((L.index - pd.Timedelta(hours=5, minutes=1)).normalize()).last().rename("sim_level")], axis=1)
    j.loc[p0:p1].to_csv(f"{run}/daily.csv")
    jj = j[["obs", "sim"]].dropna().loc[p0:p1]
    need = (pd.Timestamp(p1) - pd.Timestamp(p0)).days + 1
    if len(jj) < 0.9 * min(need, obs.loc[p0:p1].notna().sum()): raise SystemExit(f"only {len(jj)} scored days of {need}")
    out = metrics(jj.obs, jj.sim); out.update(year=y, period=[p0, p1], start=start_state(run))
    json.dump(out, open(f"{run}/score.json", "w"), indent=1); print(json.dumps(out))


if __name__ == "__main__":
    main(*sys.argv[1:3])
