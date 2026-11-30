"""Score one calib5 STAGE-2 season run at La Capilla (lower Daule, dam -> La Capilla).
  sim: frxst_pts_out.txt, feature id = Route_Link link[1520] (= 2328, La Capilla's channel cell; the same reach
       calib4/score4.py reads from CHRTOUT), streamflow m3/s.  Dam release (link[439], not a frxst point) is taken from
       daily.csv sim_release, which score5.py writes from LAKEOUT outflow before the bulky files are deleted.
  obs: CELEC daule_peripa_daily_celec.csv Q_lacapilla (identical to hydro.parquet capilla_q_m3s, max |diff| 5e-4).
       No withdrawal is fitted: La Capilla is scored directly, as WRF-RRI Hydro was.
  daily = Ecuador local day (UTC-5) mean of complete 24-hour days (score5.local_daily); window = YEARS_JSON score.
  objective = (1 - KGE) + 0.3 |sim/obs volume over the obs top-5% days - 1|   (score5.metrics, calib/score.py form)
  Check (not in the objective): natural-inflow metrics from daily.csv obs/sim (score5.py), which lower-zone
  parameters should leave unchanged apart from the reservoir's feedback.
    python score5_lower.py SEASON_RUN_DIR YEAR [YEARS_JSON=calib5/years5_22.json]
      -> score_lower.json, daily_lower.csv; score.json = score_lower.json (what dds5_lower.py reads)
"""
import json, os, shutil, sys
import numpy as np, pandas as pd, netCDF4 as nc
C5 = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5"
sys.path.insert(0, C5)
from score5 import CELEC, local_daily, metrics   # noqa: E402
FEATURE = int(np.asarray(nc.Dataset(f"{C5}/domains/base_dry/Route_Link.nc")["link"][:])[1520])


def capilla(run):
    f = pd.read_csv(f"{run}/frxst_pts_out.txt", header=None, usecols=[1, 2, 5], names=["t", "id", "q"],
                    skipinitialspace=True)
    f = f[f["id"] == FEATURE]
    return pd.Series(f["q"].astype(float).values, index=pd.to_datetime(f["t"]), name="sim").sort_index()


def main(run, y, years=f"{C5}/years5_22.json", write=True):
    v = json.load(open(years))[y]; p0, p1 = v["score"]
    c = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date")
    sim = local_daily(capilla(run))
    j = pd.concat([c["Q_lacapilla"].rename("obs"), sim.rename("sim"), c["release_river"].rename("obs_release")], axis=1)
    dpath = f"{run}/daily.csv"
    nat = pd.read_csv(dpath, index_col=0, parse_dates=True) if os.path.exists(dpath) else None
    if nat is not None: j = j.join(nat[["sim_release"]], how="left")
    jj = j[["obs", "sim"]].loc[p0:p1].dropna()
    nobs = int(c["Q_lacapilla"].loc[p0:p1].notna().sum())
    if nobs < 30 or len(jj) < 0.9 * nobs: raise SystemExit(f"only {len(jj)} scored days of {nobs} observed")
    out = metrics(jj.obs, jj.sim); out.update(year=y, period=[p0, p1], target="La Capilla Q (CELEC Q_lacapilla)",
                                             feature_id=FEATURE, n_obs_days=nobs, forcing=v["forcing"])
    if nat is not None:
        nn = nat[["obs", "sim"]].loc[p0:p1].dropna()
        if len(nn) > 30:
            m = metrics(nn.obs, nn.sim)
            out["natural_inflow_check"] = {k: m[k] for k in ("kge", "r", "bias", "peak_ratio", "objective")}
        if "sim_release" in j:
            out["mean_release_sim"] = round(float(j["sim_release"].loc[p0:p1].mean()), 1)
            out["mean_release_obs"] = round(float(j["obs_release"].loc[p0:p1].mean()), 1)
    if write:
        j.loc[p0:p1].to_csv(f"{run}/daily_lower.csv")
        json.dump(out, open(f"{run}/score_lower.json", "w"), indent=1)
        if os.path.exists(f"{run}/score.json") and not os.path.exists(f"{run}/score_upper.json"):
            shutil.move(f"{run}/score.json", f"{run}/score_upper.json")
        shutil.copyfile(f"{run}/score_lower.json", f"{run}/score.json")
    print(json.dumps(out))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) > 3 and a[3] == "--dry": main(a[0], a[1], a[2], write=False)   # read-only test on an existing run
    else: main(*a[:3])
