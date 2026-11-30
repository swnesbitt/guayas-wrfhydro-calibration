"""calib5 STAGE 2: DDS (copy of dds5.py) for the LOWER Daule zone = dam -> La Capilla (zone_lower.npz = calib3 zone v2
minus 5 GW buckets tied with the upper zone), on La Capilla (CELEC Q_lacapilla, frxst link 1520, no withdrawal fitted),
with the stage-1 upper parameters FIXED in the base domain (domains/upper_best, built by after_stage1.sh), the same
WRF-RRI Hydro cold start, and the NEW forcing pardigreg22_* (years5_22.json).  Each evaluation = the 4 calibration
seasons run in parallel (run_season5b.sh); objective = mean of the season objectives (score5_lower.py:
1 - KGE + 0.3 |top-5% volume - 1|, daily local Jan-May).  A failed season counts 9.
Same 10 multipliers and ranges as stage 1, now applied inside zone_lower on top of upper_best.
Iteration 0: defaults (all 1) and calib4 round 5 (it005_0) expressed on base_dry: calib4 multiplied calib2/full_pd,
which is base_dry x the calib2 best (checked cell by cell), so c4r5 here = C2BEST x calib4 multiplier (refkdt 1.73 is
above the DDS range 1.333 and is evaluated as is; a perturbation of it is clamped into range).
    python dds5_lower.py [n_iter=10] [K=3]   (resumable from dds2_log.csv; production first; at most 12 wrfh_cal5*
    jobs at once, stage 1 and stage 2 counted together)
Outputs: dds2_log.csv, evals2/<tag>/..., best_params.json gets "lower" (+ "lower_objective", "lower_iter").
"""
import json, math, os, random, subprocess, sys, time
W = "/data/elnino-ec/a/snesbitt/wrfhydro"; C = f"{W}/calib5"; BASE = f"{C}/domains/upper_best"; ZONE = f"{C}/zone_lower.npz"
EV = f"{C}/evals2"; YJ = f"{C}/years5_22.json"
P = {"refkdt_mult": (0.1 / 3, 4.0 / 3, False), "slope_mult": (0.0, 10.0, False), "bexp_mult": (0.4, 1.9, False),
     "smcmax_mult": (0.8, 1.2, False), "dksat_mult": (0.2, 10.0, True), "ovrough_mult": (0.2, 5.0, True),
     "retdep_mult": (0.1, 20.0, True), "mann_mult": (0.6, 1.6, False), "zmax_mult": (0.2, 5.0, False),
     "coeff_mult": (0.001, 1.0, True)}
C2 = json.load(open(f"{W}/calib2/best_only.json"))
C2BEST = {"refkdt_mult": C2["refkdt"] / 3.0, "slope_mult": C2["slope"] / 0.1, "bexp_mult": C2["bexp_mult"],
          "smcmax_mult": C2["smcmax_mult"], "dksat_mult": C2["dksat_mult"], "ovrough_mult": C2["ovrough_mult"],
          "retdep_mult": C2["retdep_mult"], "mann_mult": C2["mann_mult"], "zmax_mult": C2["zmax"] / 50.0,
          "coeff_mult": C2["coeff"] / 1.0}
C4 = json.load(open(f"{W}/calib4/best_params.json")); C4 = dict(C4["free"], **C4["fixed"])
C4R5 = {n: C2BEST[n] * C4[n] for n in P}          # calib4 multiplied full_pd = base_dry x C2BEST
YEARS = [y for y, v in json.load(open(YJ)).items() if v["role"] == "calib"]
PROD = ("rri_ec", "rri_post", "mpas_post", "mpasvec", "mpas_clean", "wrfdatos", "tablero", "ensview", "veccycle")
MAXJOBS = 12   # 2026-11-30: leaves room for the option-1 (calib6) runs
sys.path.insert(0, C); import apply_zone5

def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True).stdout
def is_prod(name): return name in PROD or name.endswith("_pre_ec2")
def production_pending():
    return any(is_prod(l.split()[0]) and "Dependency" not in l and "BeginTime" not in l
               for l in sh("squeue -u snesbitt -h -p node -t PD -o '%j %R'").splitlines() if l.strip())
def my_jobs(): return len([l for l in sh("squeue -u snesbitt -h -o '%j'").split() if l.startswith("wrfh_cal5")])
def gate(n):
    while production_pending() or my_jobs() + n > MAXJOBS: time.sleep(120)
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
    apply_zone5.apply(BASE, f"{e}/DOMAIN", p, ZONE, tag="params_lower.json")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM_")}     # nested sbatch: no leaked SLURM_*
    jids = {}
    for y in YEARS:
        if os.path.exists(f"{e}/y{y}/status") and open(f"{e}/y{y}/status").read().strip() == "done": jids[y] = ""; continue
        if os.path.exists(f"{e}/y{y}/status"): os.remove(f"{e}/y{y}/status")       # stale status from an earlier try
        gate(1)
        jids[y] = subprocess.run(["sbatch", "--parsable", "-J", f"wrfh_cal5L_{tag}_{y}", f"{C}/run_season5b.sh", e, y, YJ],
                                 capture_output=True, text=True, env=env).stdout.strip()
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
    bp = json.load(open(f"{C}/best_params.json"))      # {"upper": ...} written by after_stage1.sh; keep it
    bp.update(lower=best, lower_objective=obj, lower_iter=it, lower_zone=ZONE, lower_base=BASE)
    tmp = f"{C}/best_params.json.tmp"; json.dump(bp, open(tmp, "w"), indent=1); os.replace(tmp, f"{C}/best_params.json")
def main(n_iter=10, K=3):
    n_iter, K = int(n_iter), int(K); rng = random.Random(20261201)
    logf = f"{C}/dds2_log.csv"; best = None; best_obj = None; done_iters = -1
    if os.path.exists(logf):
        for l in open(logf).read().splitlines()[1:]:
            it, tag, obj, acc, par = l.split(";", 4); done_iters = max(done_iters, int(it))
            if acc == "1": best, best_obj = json.loads(par), float(obj)
        for it in range(1, done_iters + 1):           # replay the generator so a resume draws the same candidates
            for k in range(K): perturb(best or {n: 1.0 for n in P}, it, n_iter, rng)
    else: open(logf, "w").write("iter;tag;objective;accepted;params\n")
    if best is None:
        c0 = {"it000_default": {n: 1.0 for n in P}, "it000_c4r5": C4R5}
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
        print(f"iter {it}: best {best_obj:.4f} ({w} {res[w]['objective']})", flush=True)
if __name__ == "__main__":
    main(*sys.argv[1:])
