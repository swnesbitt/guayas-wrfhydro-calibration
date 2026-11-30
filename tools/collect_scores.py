"""Collect calib5 scores from the live tree into results/ (scores only: no observed series, no obs means/maxima).

    PYTHONNOUSERSITE=1 python -I tools/collect_scores.py [CALIB5_DIR]      (py3 env; run from the repo root)

Reads  CALIB5_DIR/evals/<tag>/score.json (DDS evaluations; since 2026-11-30 one season, 2017) and
       CALIB5_DIR/evals/<tag>/y<Y>/score.json (single seasons), CALIB5_DIR/dds_log.csv, and the step-09 smoke test
       (evals/smoke_default, archived on 2026-11-30 under archive_5season_20261130/evals/smoke_default).
       The archived 5-season DDS (iterations 0-2, 2026-11-29) is deliberately NOT collected.
Writes results/calib5_scores.csv   one row per (tag, season): KGE and its components, NSE, peak ratio, season objective
       results/calib5_evals.csv    one row per tag: objective, status (complete / partial), seasons done
       results/calib5_dds_log.csv  copy of dds_log.csv (iter;tag;objective;accepted;params - parameters, no data)
       results/calib5_start_check.json  the start state of the first completed season (reservoir and soil checks)
Dropped on purpose: mean_obs, max_obs, mean_sim, max_sim (derived from private CELEC flows) and daily.csv.
"""
import csv, glob, json, os, shutil, sys

C5 = sys.argv[1] if len(sys.argv) > 1 else "/data/elnino-ec/a/snesbitt/wrfhydro/calib5"
OUT = "results"
KEEP = ["n", "r", "bias", "gamma", "kge", "nse", "peak_ratio", "objective"]
years = json.load(open(f"{C5}/years5.json"))

rows, evals, start = [], [], None
dirs = sorted(glob.glob(f"{C5}/evals/*/"))
if not any(d.rstrip("/").endswith("smoke_default") for d in dirs):
    dirs = sorted(glob.glob(f"{C5}/archive_*/evals/smoke_default/")) + dirs
for e in dirs:
    tag = os.path.basename(e.rstrip("/"))
    done = []
    for ys in sorted(glob.glob(f"{e}y*/score.json")):
        s = json.load(open(ys)); y = s["year"]
        st = open(os.path.join(os.path.dirname(ys), "status")).read().strip() if os.path.exists(os.path.join(os.path.dirname(ys), "status")) else ""
        if st != "done":
            continue
        done.append(y)
        rows.append({"tag": tag, "year": y, "role": years.get(y, {}).get("role", ""),
                     "period": "..".join(s.get("period", [])), **{k: s.get(k) for k in KEEP}})
        if start is None and "start" in s:
            start = {"tag": tag, "year": y, **s["start"]}
    obj = None
    if os.path.exists(f"{e}score.json"):
        obj = json.load(open(f"{e}score.json")).get("objective")
    evals.append({"tag": tag, "objective": obj, "seasons_done": " ".join(done),
                  "status": "complete" if obj is not None else ("partial" if done else "running")})

os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/calib5_scores.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["tag", "year", "role", "period"] + KEEP); w.writeheader(); w.writerows(rows)
with open(f"{OUT}/calib5_evals.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["tag", "objective", "status", "seasons_done"]); w.writeheader(); w.writerows(evals)
if os.path.exists(f"{C5}/dds_log.csv"):
    shutil.copyfile(f"{C5}/dds_log.csv", f"{OUT}/calib5_dds_log.csv")
if start:
    json.dump(start, open(f"{OUT}/calib5_start_check.json", "w"), indent=1)
print(len(rows), "season rows;", len(evals), "evaluations")
for ev in evals:
    print(f"  {ev['tag']:<16} {ev['status']:<9} objective {ev['objective']}  seasons {ev['seasons_done']}")
