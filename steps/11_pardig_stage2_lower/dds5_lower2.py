"""calib5 STAGE 2 RESTART ("dds3", 2026-11-30; Steve: "stop stage 2 now and restart with the fixes").
Copy of dds5_lower.py (the rule-release stage 2, stopped at iteration 7, archived in archive_stage2_rule_20261130/)
with two fixes from calib5/sensitivity (README.md, results.md):
  1. OBSERVED DAM RELEASE during calibration: every season runs on build v5.4.0-spatial-rri3 with reservoir_rule.txt
     `release_series` = CELEC daily release_river for the whole run, 1 Oct -> 31 May (run_season5c.sh ->
     sensitivity/add_release_series.py, CELEC file read in place).  The rule's poorly timed release no longer
     contaminates the lower-zone objective.  VALIDATION AFTERWARDS USES THE RULE AGAIN (run_season5b.sh / rri2).
  2. SLOWER LOWER-ZONE RUNOFF ALLOWED: ovrough and retdep ranges widened upward (it002_0/it006_2 sat near the bottom,
     ovrough ~0.22, retdep ~0.16); LKSATFAC and the GW bucket exponent are FREE in the lower zone only
     (apply_zone5b.py: Fulldom LKSATFAC on zone routing cells, GWBUCKPARM Expon on zone buckets).
Unchanged: base domains/upper_best (stage-1 upper parameters fixed), zone_lower.npz, dry cold start + S0_clim,
pardigreg22 forcing (years5_22.json), seasons 2019/2021/2023/2025, objective = mean over seasons of
(1 - KGE) + 0.3 |top-5 % volume - 1| at La Capilla (CELEC Q_lacapilla, score5_lower.py), failed season = 9.
Iteration 0: it000_default (all 1), it000_it006_2 (archived stage-2 best, objective 0.5646 with the rule),
it000_slow (it006_2 with ovrough x3, retdep x3, refkdt x0.7, lksatfac x10).
    python dds5_lower2.py [n_iter=10] [K=3]   (resumable from dds3_log.csv)
Jobs wrfh_cal5M_*; production first (incl. wrfh_ctl); at most 12 jobs counting all wrfh_cal5* and wrfh_sens*;
snesbitt's nodes on `node` kept <= NODECAP; SLURM_* stripped; `node` partition only (never elnino-ec).
Outputs: dds3_log.csv, evals3/<tag>/..., best_params.json gets "lower_obsrel" (+ "lower_obsrel_objective",
"lower_obsrel_iter"); the archived rule-release "lower" keys are left as they are.
"""
import json, math, os, random, subprocess, sys, time
W = "/data/elnino-ec/a/snesbitt/wrfhydro"; C = f"{W}/calib5"; BASE = f"{C}/domains/upper_best"; ZONE = f"{C}/zone_lower.npz"
EV = f"{C}/evals3"; YJ = f"{C}/years5_22.json"; RUN = f"{C}/run_season5c.sh"
P = {"refkdt_mult": (0.1 / 3, 4.0 / 3, False), "slope_mult": (0.0, 10.0, False), "bexp_mult": (0.4, 1.9, False),
     "smcmax_mult": (0.8, 1.2, False), "dksat_mult": (0.2, 10.0, True),
     "ovrough_mult": (0.2, 15.0, True),     # was 0.2-5   (it006_2 0.220 -> up to x68)
     "retdep_mult": (0.1, 50.0, True),      # was 0.1-20  (it006_2 0.157 -> up to x319)
     "mann_mult": (0.6, 1.6, False), "zmax_mult": (0.2, 5.0, False), "coeff_mult": (0.001, 1.0, True),
     "lksatfac_mult": (0.01, 10.0, True),   # NEW: x default LKSATFAC 1000 = calib2's absolute 10-10,000
     "expon_mult": (1.0 / 3, 8.0 / 3, False)}  # NEW: x default Expon 3 = calib2's absolute 1-8
ARCH = f"{C}/archive_stage2_rule_20261130/evals2/it006_2/params.json"
IT006_2 = dict({n: 1.0 for n in P}, **json.load(open(ARCH)))
SLOW = dict(IT006_2, ovrough_mult=IT006_2["ovrough_mult"] * 3, retdep_mult=IT006_2["retdep_mult"] * 3,
            refkdt_mult=IT006_2["refkdt_mult"] * 0.7, lksatfac_mult=IT006_2["lksatfac_mult"] * 10)
YEARS = [y for y, v in json.load(open(YJ)).items() if v["role"] == "calib"]
PROD = ("rri_ec", "rri_post", "mpas_post", "mpasvec", "mpas_clean", "wrfdatos", "tablero", "ensview", "veccycle",
        "wrfh_ctl")
MAXJOBS = 12          # all wrfh_cal5* + wrfh_sens* jobs together
NODECAP = 17          # snesbitt's nodes on `node` (QOS cap 20; 3 left free for production bursts)
sys.path.insert(0, C); import apply_zone5b

def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True).stdout
def is_prod(name): return name in PROD or name.endswith("_pre_ec2")
def waiting(reason): return any(k in reason for k in ("Dependency", "BeginTime", "JobHeld"))
def production_pending():
    return any(is_prod(l.split()[0]) and not waiting(l)
               for l in sh("squeue -u snesbitt -h -p node -t PD -o '%j %R'").splitlines() if l.strip())
def my_jobs(): return len([l for l in sh("squeue -u snesbitt -h -o '%j'").split() if l.startswith(("wrfh_cal5", "wrfh_sens"))])
def nodes_used():
    n = 0
    for l in sh("squeue -u snesbitt -h -p node -o '%D|%T|%R'").splitlines():
        d, st, r = (l.split("|") + ["", "", ""])[:3]
        if st == "PENDING" and waiting(r): continue
        n += int(d) if d.isdigit() else 1
    return n
def gate(n):
    while production_pending() or my_jobs() + n > MAXJOBS or nodes_used() + n > NODECAP: time.sleep(120)
def to_u(n, x): lo, hi, lg = P[n]; return (math.log(x) - math.log(lo)) / (math.log(hi) - math.log(lo)) if lg else (x - lo) / (hi - lo)
def from_u(n, u):
    lo, hi, lg = P[n]; u = min(max(u, 0.0), 1.0)
    return math.exp(math.log(lo) + u * (math.log(hi) - math.log(lo))) if lg else lo + u * (hi - lo)
def perturb(best, it, n_iter, rng, r=0.2):
    pin = 1.0 - math.log(it) / math.log(n_iter) if n_iter > 1 else 0.0
    pick = [n for n in P if rng.random() < pin] or [rng.choice(list(P))]; cand = dict(best)
    for n in pick:
        u = to_u(n, min(max(best[n], P[n][0]), P[n][1])) + r * rng.gauss(0, 1)
        cand[n] = from_u(n, -u if u < 0 else (2 - u if u > 1 else u))
    return cand
def submit(tag, p):
    e = f"{EV}/{tag}"; os.makedirs(e, exist_ok=True)
    json.dump(p, open(f"{e}/params.json", "w"), indent=1)
    apply_zone5b.apply(BASE, f"{e}/DOMAIN", p, ZONE, tag="params_lower.json")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM_")}     # nested sbatch: no leaked SLURM_*
    jids = {}
    for y in YEARS:
        if os.path.exists(f"{e}/y{y}/status") and open(f"{e}/y{y}/status").read().strip() == "done": jids[y] = ""; continue
        if os.path.exists(f"{e}/y{y}/status"): os.remove(f"{e}/y{y}/status")       # stale status from an earlier try
        gate(1)
        jids[y] = subprocess.run(["sbatch", "--parsable", "-p", "node", "-J", f"wrfh_cal5M_{tag}_{y}", RUN, e, y, YJ],
                                 capture_output=True, text=True, env=env).stdout.strip()
        print(time.strftime("%H:%MZ", time.gmtime()), "submitted", tag, y, jids[y], flush=True)
        time.sleep(2)
    return e, jids
def ended(j):
    """True only when Slurm says the job is over (a transient empty squeue must not fail a season)."""
    if not j: return True
    if sh(f"squeue -h -j {j}").strip(): return False
    st = sh(f"sacct -n -X -j {j} -o State%30").split()
    return bool(st) and st[0] not in ("PENDING", "RUNNING", "REQUEUED", "RESIZING", "SUSPENDED")
def wait(evals):
    res = {}
    while len(res) < len(evals):
        for tag, (e, jids) in evals.items():
            if tag in res: continue
            sc, done = [], True
            for y, j in jids.items():
                st = open(f"{e}/y{y}/status").read().strip() if os.path.exists(f"{e}/y{y}/status") else ""
                if st == "done": sc.append(json.load(open(f"{e}/y{y}/score.json")))
                elif st.startswith("FAIL"): sc.append({"objective": 9.0, "failed": y, "status": st})
                elif ended(j):
                    time.sleep(5); st = open(f"{e}/y{y}/status").read().strip() if os.path.exists(f"{e}/y{y}/status") else ""
                    if st == "done": sc.append(json.load(open(f"{e}/y{y}/score.json")))
                    else: sc.append({"objective": 9.0, "failed": y, "status": st or "job ended without status"})
                else: done = False
            if done:
                res[tag] = {"objective": round(sum(s["objective"] for s in sc) / len(sc), 5), "seasons": sc}
                json.dump(res[tag], open(f"{e}/score.json", "w"), indent=1)
        if len(res) < len(evals): time.sleep(60)
    return res
def save_best(best, obj, it):
    bp = json.load(open(f"{C}/best_params.json"))      # keep "upper" and the archived rule-release "lower"
    bp.update(lower_obsrel=best, lower_obsrel_objective=obj, lower_obsrel_iter=it, lower_obsrel_zone=ZONE,
              lower_obsrel_base=BASE, lower_obsrel_note="stage-2 restart dds3: CELEC observed release during "
              "calibration (rri3 release_series), widened ovrough/retdep, free lksatfac/expon; validate with the rule")
    tmp = f"{C}/best_params.json.tmp"; json.dump(bp, open(tmp, "w"), indent=1); os.replace(tmp, f"{C}/best_params.json")
def main(n_iter=10, K=3):
    n_iter, K = int(n_iter), int(K); rng = random.Random(20261202)
    logf = f"{C}/dds3_log.csv"; best = None; best_obj = None; done_iters = -1
    if os.path.exists(logf):
        for l in open(logf).read().splitlines()[1:]:
            it, tag, obj, acc, par = l.split(";", 4); done_iters = max(done_iters, int(it))
            if acc == "1": best, best_obj = json.loads(par), float(obj)
        for it in range(1, done_iters + 1):           # replay the generator so a resume draws the same candidates
            for k in range(K): perturb(best or {n: 1.0 for n in P}, it, n_iter, rng)
    else: open(logf, "w").write("iter;tag;objective;accepted;params\n")
    if best is None:
        c0 = {"it000_default": {n: 1.0 for n in P}, "it000_it006_2": IT006_2, "it000_slow": SLOW}
        r = wait({t: submit(t, p) for t, p in c0.items()}); w = min(r, key=lambda t: r[t]["objective"])
        for t in c0: open(logf, "a").write(f"0;{t};{r[t]['objective']};{int(t == w)};{json.dumps(c0[t])}\n")
        best, best_obj, done_iters = c0[w], r[w]["objective"], 0
        save_best(best, best_obj, 0); print("iteration 0", {t: r[t]["objective"] for t in r}, flush=True)
    for it in range(done_iters + 1, n_iter + 1):
        cands = {f"it{it:03d}_{k}": perturb(best, it, n_iter, rng) for k in range(K)}
        res = wait({t: submit(t, p) for t, p in cands.items()}); w = min(res, key=lambda t: res[t]["objective"])
        for t in cands:
            open(logf, "a").write(f"{it};{t};{res[t]['objective']};{int(t == w and res[t]['objective'] < best_obj)};{json.dumps(cands[t])}\n")
        if res[w]["objective"] < best_obj: best, best_obj = cands[w], res[w]["objective"]
        save_best(best, best_obj, it)
        print(time.strftime("%H:%MZ", time.gmtime()), f"iter {it}: best {best_obj:.4f} ({w} {res[w]['objective']})", flush=True)
if __name__ == "__main__":
    main(*sys.argv[1:])
