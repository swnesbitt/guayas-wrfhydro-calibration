"""calib5 validation of the stage-2 restart best (dds3 it010_0) -- 2026-12-01 (Steve: "yeppers").

Submits full-domain cold-start seasons (make_run5.py: 1 Oct 01Z, dry soils, S0_clim, pardigreg22 forcing) for four
parameter sets, in priority order, gated like dds5_lower2.py:
  1. it010_0_rule    evals3/it010_0/DOMAIN, RULE release (run_season5b.sh = build rri2), all 10 seasons
  2. it006_2_rule    archive_stage2_rule_20261130/evals2/it006_2/DOMAIN, rule, 6 validation/test seasons
                     (its 4 calibration seasons are the archived rule runs, same script/forcing -> reused)
     calib6_rule     calib6/evals/it010_0/DOMAIN (RRI-style calibration, whole-domain multipliers), rule, 10 seasons
  3. it010_0_obsrel  evals3/it010_0/DOMAIN, OBSERVED CELEC release (run_season5c.sh = rri3 + release_series),
                     6 validation/test seasons (the 4 calibration seasons are the dds3 runs in evals3/it010_0 -> reused)
Seasons file: validation_dds3/years5_val.json (= years5_22.json; 2026 runs to 2026-11-04 23Z, CELEC's last day).
Jobs wrfh_cal5V_<set>_<Y>; at most 12 wrfh_cal5*/wrfh_sens* jobs; snesbitt's nodes on `node` <= 17; no submission while
a production job is pending on node; SLURM_* stripped; `node` only (never elnino-ec). Resumable: seasons with
status 'done' are skipped.
    nohup python -I validate.py > logs/validate.log 2>&1 &
"""
import json, os, subprocess, sys, time
C5 = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5"; V = f"{C5}/validation_dds3"; YJ = f"{V}/years5_val.json"
sys.path.insert(0, C5)
import dds5_lower2 as G          # gate(), production_pending(), my_jobs(), nodes_used() -- same rules as dds3

VAL = ["2017", "2026", "2018", "2020", "2022", "2024"]; CAL = ["2019", "2021", "2023", "2025"]
SETS = [  # name, domain, script, years
    ("it010_0_rule", f"{C5}/evals3/it010_0/DOMAIN", f"{C5}/run_season5b.sh", VAL + CAL),
    ("it006_2_rule", f"{C5}/archive_stage2_rule_20261130/evals2/it006_2/DOMAIN", f"{C5}/run_season5b.sh", VAL),
    ("calib6_rule", "/data/elnino-ec/a/snesbitt/wrfhydro/calib6/evals/it010_0/DOMAIN", f"{C5}/run_season5b.sh", VAL + CAL),
    ("it010_0_obsrel", f"{C5}/evals3/it010_0/DOMAIN", f"{C5}/run_season5c.sh", VAL),
]


def main():
    env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM_")}
    for name, dom, script, years in SETS:
        e = f"{V}/{name}"; os.makedirs(e, exist_ok=True)
        if not os.path.islink(f"{e}/DOMAIN"): os.symlink(dom, f"{e}/DOMAIN")
        for y in years:
            st = f"{e}/y{y}/status"
            if os.path.exists(st) and open(st).read().strip() == "done": continue
            G.gate(1)
            j = subprocess.run(["sbatch", "--parsable", "-p", "node", "-A", "snesbitt-group", "--export=NONE",
                                "-J", f"wrfh_cal5V_{name}_{y}", script, e, y, YJ],
                               capture_output=True, text=True, env=env)
            print(time.strftime("%H:%MZ", time.gmtime()), "submitted", name, y, j.stdout.strip(), j.stderr.strip(),
                  flush=True)
            time.sleep(3)
    print(time.strftime("%H:%MZ", time.gmtime()), "all submitted", flush=True)


if __name__ == "__main__":
    main()
