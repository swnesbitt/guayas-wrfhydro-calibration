"""Compare the best PARDIG-calibration set (calib5) with the best RRI-calibration set (calib6) -- run when both
calibrations have finished.  Two steps:

    python compare.py submit [--dry]   build the two domains, submit every validation run (gated like dds6: no submission
                                       while production is pending on node; at most 6 wrfh_cal6_* jobs; SLURM_* stripped)
    python compare.py table [--local]  score whatever has finished -> compare/table.csv (+ printed)

Sets
  calib5_best  calib5/best_params.json "upper" on calib5/domains/base_dry in zone_upper.npz; if a stage-2 result exists
               (best_params.json key "lower", or calib5/best_params_lower.json key "lower"/"params") it is chained in
               zone_lower.npz.  No reservoir parameter: 2002/2003 use Deffi's w4_c09 res_f0 0.30978.
  calib6_best  calib6/best_params.json "params": the 10 multipliers on the whole domain; its res_f0 for 2002/2003.
Runs (compare/<set>/y<Y>/), all full-domain cold starts with the dry (wilting-point) soils of base_dry:
  2017, 2018, 2020, 2022, 2024, 2026   calib5/years5.json (1 Oct 01Z start, regional PARDIG pardigreg_*), reservoir =
        flood_v3 rule + Baba climatology + S0_clim (calib5/make_run5.py) = WRF-RRI Hydro's reservoir_v2 as in Deffi's
        2017 case.
  2002, 2003   calib6/years6.json (1 Oct 00Z start, Deffi's IMERG-corrected-CHIRPS rain), Hanasaki reservoir
        (calib6/make_run6.py) as in her RRI_v3_2002_2003.  Deffi's rain exists only for her periods.
Scores (daily means; default = UTC days of hour-ending 01..24 values, as RRI's daily sim; --local = Ecuador days UTC-5)
  2017 La Capilla vs CELEC Q_lacapilla on 30 Nov 2016 - 30 May 2017 (the reports' RRI comparison window; WRF-RRI Hydro
       hindcast KGE 0.655, rri/hindcast/validation/verdict.json) and
       1 Jan - 31 May 2017 (Deffi's analyze_2017.py window; her R6_wrfbc_w4_c09_tide KGE_LC 0.549, KGE_inflow 0.137)
  natural inflow (CELEC inflow - transfer_from_baba) vs LAKEOUT inflow of lake 1, same windows / seasons
  2018, 2020, 2022, 2024 (1 Jan - 31 May) and 2026 (1 Jan - 4 Nov, CELEC's end) at La Capilla and natural inflow
  2002, 2003 (1 Jan - 31 May) at GRDC La Capilla (3844400) and Vinces (3844450); Deffi's KGE_cal for w4_c09
KGE = 2009 form (alpha = std ratio), as Deffi's scorers.  Observations are read in place and nothing is copied.
"""
import glob, json, math, os, subprocess, sys
import numpy as np, pandas as pd, netCDF4 as nc
W = "/data/elnino-ec/a/snesbitt/wrfhydro"; C5 = f"{W}/calib5"; C6 = f"{W}/calib6"; OUT = f"{C6}/compare"
sys.path.insert(0, C5); sys.path.insert(0, C6)
import apply_zone5, dds6, score6
CELEC = "/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv"
FLOOD_YEARS = ["2017", "2018", "2020", "2022", "2024", "2026"]; RRI_YEARS = ["2002", "2003"]
LC, VI = 2328, 2432
DEFFI = {("2017", "LaCapilla_CELEC", "2016-11-30", "2017-05-30"): 0.655,       # rri/hindcast/validation/verdict.json
         ("2017", "LaCapilla_CELEC", "2017-01-01", "2017-05-31"): 0.549,       # RRI_2017_case/report/table_2017.csv R6
         ("2017", "natural_inflow", "2017-01-01", "2017-05-31"): 0.137,
         ("2002", "3844400", "2002-01-01", "2002-05-31"): 0.7563693072669482,   # RRI_v3_2002_2003 leaderboard w4_c09
         ("2002", "3844450", "2002-01-01", "2002-05-31"): 0.797884406541365,
         ("2003", "3844400", "2003-01-01", "2003-05-31"): 0.6652818376536933,
         ("2003", "3844450", "2003-01-01", "2003-05-31"): 0.6252555548379388}


def sets():
    s = {}
    b5 = json.load(open(f"{C5}/best_params.json"))
    low = b5.get("lower")
    if low is None and os.path.exists(f"{C5}/best_params_lower.json"):
        j = json.load(open(f"{C5}/best_params_lower.json")); low = j.get("lower", j.get("params"))
    s["calib5_best"] = dict(upper=b5["upper"], lower=low, res_f0=dds6.F0_W4C09)
    b6 = json.load(open(f"{C6}/best_params.json"))["params"]
    s["calib6_best"] = dict(whole={k: v for k, v in b6.items() if k.endswith("_mult")}, res_f0=b6["res_f0"])
    return s


def build_domain(name, p):
    d = f"{OUT}/{name}/DOMAIN"
    if os.path.exists(f"{d}/params_zone.json") or os.path.exists(f"{d}/params_lower.json"): return d
    if "whole" in p: apply_zone5.apply(dds6.BASE, d, p["whole"], dds6.ZONE)
    elif p.get("lower"):
        apply_zone5.apply(dds6.BASE, f"{OUT}/{name}/DOMAIN_upper", p["upper"], f"{C5}/zone_upper.npz")
        apply_zone5.apply(f"{OUT}/{name}/DOMAIN_upper", d, p["lower"], f"{C5}/zone_lower.npz", tag="params_lower.json")
    else: apply_zone5.apply(dds6.BASE, d, p["upper"], f"{C5}/zone_upper.npz")
    return d


def submit(dry=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM_")}
    for name, p in sets().items():
        e = f"{OUT}/{name}"; os.makedirs(e, exist_ok=True); json.dump(p, open(f"{e}/set.json", "w"), indent=1)
        json.dump({"res_f0": p["res_f0"]}, open(f"{e}/params.json", "w"))
        build_domain(name, p)
        for y in FLOOD_YEARS + RRI_YEARS:
            if os.path.exists(f"{e}/y{y}/status") and open(f"{e}/y{y}/status").read().strip() == "done": continue
            mode = "flood" if y in FLOOD_YEARS else "hanasaki"
            cmd = ["sbatch", "--parsable", "-J", f"wrfh_cal6_val_{name}_{y}", f"{C6}/run_val6.sh", e, y, mode]
            if dry: print(" ".join(cmd)); continue
            dds6.gate(1)
            print(name, y, subprocess.run(cmd, capture_output=True, text=True, env=env).stdout.strip(), flush=True)


def daily(s, local):
    k = (s.index - pd.Timedelta(hours=5 if local else 0, minutes=1)).normalize()
    g = s.groupby(k); return g.mean()[g.count() >= 24]


def kge(o, s):
    ok = o.notna() & s.notna(); o, s = o[ok].values, s[ok].values
    if len(o) < 2: return dict(n=int(len(o)), KGE=float("nan"))
    r = float(np.corrcoef(o, s)[0, 1]); a = float(s.std() / o.std()); b = float(s.mean() / o.mean())
    return dict(n=int(len(o)), KGE=round(1 - math.sqrt((r - 1) ** 2 + (a - 1) ** 2 + (b - 1) ** 2), 3), r=round(r, 3),
                alpha=round(a, 3), beta=round(b, 3), mean_obs=round(float(o.mean()), 1), mean_sim=round(float(s.mean()), 1))


def table(local=False):
    cel = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date")
    nat = (cel.inflow - cel.transfer_from_baba.fillna(0.0)).clip(lower=0)
    rows = []
    for name in ("calib5_best", "calib6_best"):
        for y in FLOOD_YEARS + RRI_YEARS:
            f = f"{OUT}/{name}/y{y}/series.csv"
            if not os.path.exists(f): continue
            S = pd.read_csv(f, index_col=0, parse_dates=True)
            if y in RRI_YEARS:
                for gid, col in (("3844400", "q_lacapilla"), ("3844450", "q_vinces")):
                    a, b = f"{y}-01-01", f"{y}-05-31"; d = daily(S[col], local).loc[a:b]
                    o = score6.observations(gid).reindex(d.index)
                    rows.append(dict(set=name, year=y, target=gid, start=a, end=b, **kge(o, d), RRI_KGE=DEFFI.get((y, gid, a, b))))
                continue
            wins = [("2016-11-30", "2017-05-30"), ("2017-01-01", "2017-05-31")] if y == "2017" else \
                   [("2026-01-01", "2026-11-04")] if y == "2026" else [(f"{y}-01-01", f"{y}-05-31")]
            for a, b in wins:
                for tgt, col, obs in (("LaCapilla_CELEC", "q_lacapilla", cel.Q_lacapilla), ("natural_inflow", "lake_inflow", nat)):
                    d = daily(S[col], local).loc[a:b]
                    rows.append(dict(set=name, year=y, target=tgt, start=a, end=b, **kge(obs.reindex(d.index), d),
                                     RRI_KGE=DEFFI.get((y, tgt, a, b))))
    T = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True)
    T.to_csv(f"{OUT}/table{'_local' if local else ''}.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_rows", 200): print(T.to_string(index=False))


if __name__ == "__main__":
    if sys.argv[1] == "submit": submit("--dry" in sys.argv)
    else: table("--local" in sys.argv)
