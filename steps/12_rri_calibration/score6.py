"""Score one calib6 season run as Deffi Putri's RRI_v3_2002_2003/eval_one.py scores hers.

  sim: frxst_pts_out.txt hourly discharge at La Capilla (Route_Link row 1520, link 2328; GRDC 3844400) and Vinces
       (row 1586, link 2432; D8 area 4,403 km2 vs GRDC 4,400 km2; calib6/vinces_area.py).
  daily: her day d = mean of the 24 hourly values ending 01..24 UTC of day d (RRI qr_000001.. are hour ends from the
       00 UTC start; day d = qr[d*24 : (d+1)*24]).  That is the UTC day, not the local day.
  obs: GRDC daily discharge read in place from her observations/GRDC_5stations.zip with her parser (dds_core.observations:
       'YYYY-MM-DD;hh:mm; value', finite and >= 0 kept).  Missing days are dropped; >= 120 valid pairs required
       (config.json minimum_valid_days), else that station-year is NaN and the season fails.
  KGE: her kge_parts(): r, alpha = std(s)/std(o) (population std), beta = mean(s)/mean(o) (KGE 2009, not 2012).
  Also the start state (calib5/score5.start_state: reservoir storage, first LDASOUT soil moisture vs wrfinput) and
  the simulated reservoir release / inflow means from LAKEOUT.
    python score6.py SEASON_RUN_DIR YEAR   -> score.json, daily.csv in the run dir
"""
import glob, json, math, os, re, sys, zipfile
import numpy as np, pandas as pd, netCDF4 as nc
C6 = "/data/elnino-ec/a/snesbitt/wrfhydro/calib6"
sys.path.insert(0, "/data/elnino-ec/a/snesbitt/wrfhydro/calib5")
from score5 import start_state                                     # read-only reuse
GRDC = "/data/francina/b/deffip2/RRI_CUI/Project/Ecuador_test/RRI_v3_2002_2003/observations/GRDC_5stations.zip"
STATIONS = {"3844400": 2328, "3844450": 2432}                       # GRDC id -> WRF-Hydro link
MIN_DAYS = 120


def observations(gid, z=GRDC):
    with zipfile.ZipFile(z) as f: lines = f.read(gid + "_Q_Day.Cmd.txt").decode("latin-1").splitlines()
    out = {}
    for line in lines:
        m = re.match(r"^(\d{4}-\d\d-\d\d);[^;]*;\s*([-+\d.eE]+)", line)
        if m:
            v = float(m.group(2))
            if math.isfinite(v) and v >= 0: out[m.group(1)] = v
    return pd.Series(out, dtype=float).rename(index=pd.Timestamp)


def kge_parts(o, s):
    o = np.asarray(o, float); s = np.asarray(s, float)
    r = float(np.corrcoef(o, s)[0, 1]); a = float(np.std(s) / np.std(o)); b = float(np.mean(s) / np.mean(o))
    return 1 - math.sqrt((r - 1) ** 2 + (a - 1) ** 2 + (b - 1) ** 2), r, a, b


def read_frxst(run):
    f = pd.read_csv(f"{run}/frxst_pts_out.txt", header=None, skipinitialspace=True,
                    names=["sec", "time", "link", "lon", "lat", "q", "qcfs", "stage"])
    f["time"] = pd.to_datetime(f["time"])
    return f.pivot_table(index="time", columns="link", values="q")


def utc_daily(s):
    k = (s.index - pd.Timedelta(minutes=1)).normalize()            # hour-ending 01..24 UTC -> that UTC day
    g = s.groupby(k); return g.mean()[g.count() >= 24]


def lake_means(run, p0, p1):
    rows = []
    for f in sorted(glob.glob(f"{run}/*.LAKEOUT_DOMAIN1")):
        t = pd.Timestamp(os.path.basename(f)[:12])
        with nc.Dataset(f) as d:
            ids = np.asarray(d["feature_id"][:]) if "feature_id" in d.variables else np.array([1])
            i = int(np.nonzero(ids == 1)[0][0]) if (ids == 1).any() else 0
            rows.append((t, float(d["inflow"][i]), float(d["outflow"][i]), float(d["water_sfc_elev"][i])))
    if not rows: return {}
    L = pd.DataFrame(rows, columns=["t", "inflow", "outflow", "elev"]).set_index("t")
    w = L.loc[p0:p1]
    return dict(release_mean=round(float(L.outflow.iloc[24:].mean()), 3), release_min=round(float(L.outflow.iloc[24:].min()), 3),
                release_max=round(float(L.outflow.iloc[24:].max()), 3), inflow_mean_season=round(float(L.inflow.mean()), 2),
                inflow_mean_window=round(float(w.inflow.mean()), 2), level_start=round(float(L.elev.iloc[1]), 3),
                level_end=round(float(L.elev.iloc[-1]), 3))


def main(run, y):
    v = json.load(open(f"{C6}/years6.json"))[y]; p0, p1 = v["score"]
    Q = read_frxst(run)
    out = dict(year=y, period=[p0, p1], KGE={}, r={}, alpha={}, beta={}, n={})
    days = pd.date_range(p0, p1, freq="D"); cols = {}
    for gid, link in STATIONS.items():
        sim = utc_daily(Q[link]).reindex(days); obs = observations(gid).reindex(days)
        cols[f"obs_{gid}"] = obs; cols[f"sim_{gid}"] = sim
        ok = obs.notna() & np.isfinite(sim)
        key = f"{gid}_{y}"; out["n"][key] = int(ok.sum())
        k, r, a, b = kge_parts(obs[ok], sim[ok]) if ok.sum() >= MIN_DAYS else (float("nan"),) * 4
        out["KGE"][key], out["r"][key], out["alpha"][key], out["beta"][key] = (round(x, 5) for x in (k, r, a, b))
        out[f"mean_obs_{gid}"] = round(float(obs[ok].mean()), 1); out[f"mean_sim_{gid}"] = round(float(sim[ok].mean()), 1)
        out[f"max_obs_{gid}"] = round(float(obs[ok].max()), 1); out[f"max_sim_{gid}"] = round(float(sim[ok].max()), 1)
    pd.DataFrame(cols).to_csv(f"{run}/daily.csv")
    out["reservoir"] = lake_means(run, p0, p1); out["start"] = start_state(run)
    json.dump(out, open(f"{run}/score.json", "w"), indent=1); print(json.dumps(out))
    if not all(np.isfinite(list(out["KGE"].values()))): raise SystemExit("station-year with < 120 valid days or NaN KGE")


if __name__ == "__main__":
    main(*sys.argv[1:3])
