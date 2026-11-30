"""calib6 = option 1: WRF-Hydro calibrated exactly as Deffi Putri calibrated WRF-RRI Hydro (RRI_v3_2002_2003, the
wave calibration that produced w4_c09).  DDS (Tolson & Shoemaker 2007, batch variant as calib5/dds5.py).

Each evaluation = the two seasons of years6.json run in parallel (run_season6.sh):
  2002: cold start 2001-10-01 00Z, scored 1 Jan - 31 May 2002;  2003: cold start 2002-10-01 00Z, scored 1 Jan - 31 May 2003
  (her config.json periods: spinup_start 1 Oct of the previous year, separate cold start per year, init_flags 0 0 0 0).
Objective = 1 - score, with her score = 0.7 min(KGE) + 0.3 mean(KGE) over the four station-years
  3844400_2002, 3844450_2002, 3844400_2003, 3844450_2003 (eval_one.py; her leaderboard 'score' column).
  The plain mean KGE is logged too (dds_log.csv 'mean_kge').  A failed season -> objective 9.
Free parameters, whole domain (zone_all.npz through calib5/apply_zone5.apply on calib5/domains/base_dry):
  the 10 calib5 multipliers with calib5's ranges, plus her reservoir parameter res_f0 (0.3-1.0 linear, her
  search_space), which sets the Hanasaki start storage and so the constant dam release (make_run6.py).
Iteration 0: it000_default (all multipliers 1) and it000_c2best (calib2 best as multipliers, whole domain), both with
  res_f0 = her w4_c09 value 0.30978.
    python dds6.py [n_iter=10] [K=3]   (resumable from dds_log.csv; production first; at most 6 calib6 jobs at once)
"""
import json, math, os, random, subprocess, sys, time
W = "/data/elnino-ec/a/snesbitt/wrfhydro"; C = f"{W}/calib6"; BASE = f"{W}/calib5/domains/base_dry"; ZONE = f"{C}/zone_all.npz"
P = {"refkdt_mult": (0.1 / 3, 4.0 / 3, False), "slope_mult": (0.0, 10.0, False), "bexp_mult": (0.4, 1.9, False),
     "smcmax_mult": (0.8, 1.2, False), "dksat_mult": (0.2, 10.0, True), "ovrough_mult": (0.2, 5.0, True),
     "retdep_mult": (0.1, 20.0, True), "mann_mult": (0.6, 1.6, False), "zmax_mult": (0.2, 5.0, False),
     "coeff_mult": (0.001, 1.0, True)}
# 2026-11-30 (Steve): res_f0 FIXED at her w4_c09 value 0.30978 (not calibrated); it stays in every parameter dict as a constant.
F0_W4C09 = 0.30978070669486146
C2 = json.load(open(f"{W}/calib2/best_only.json"))
C2BEST = {"refkdt_mult": C2["refkdt"] / 3.0, "slope_mult": C2["slope"] / 0.1, "bexp_mult": C2["bexp_mult"],
          "smcmax_mult": C2["smcmax_mult"], "dksat_mult": C2["dksat_mult"], "ovrough_mult": C2["ovrough_mult"],
          "retdep_mult": C2["retdep_mult"], "mann_mult": C2["mann_mult"], "zmax_mult": C2["zmax"] / 50.0,
          "coeff_mult": C2["coeff"] / 1.0, "res_f0": F0_W4C09}
DEFAULT = dict({n: 1.0 for n in P}, res_f0=F0_W4C09)
YEARS = [y for y, v in json.load(open(f"{C}/years6.json")).items() if v["role"] == "calib"]
PROD = ("rri_ec", "rri_post", "mpas_post", "mpasvec", "mpas_clean", "wrfdatos", "tablero", "ensview", "veccycle")
MAXJOBS = 6
sys.path.insert(0, f"{W}/calib5"); import apply_zone5          # read-only reuse


def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True).stdout
def is_prod(name): return name in PROD or name.endswith("_pre_ec2")
def production_pending():
    return any(is_prod(l.split()[0]) and "Dependency" not in l and "BeginTime" not in l
               for l in sh("squeue -u snesbitt -h -p node -t PD -o '%j %R'").splitlines() if l.strip())
def my_jobs(): return len([l for l in sh("squeue -u snesbitt -h -o '%j'").split() if l.startswith("wrfh_cal6")])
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
    e = f"{C}/evals/{tag}"; os.makedirs(e, exist_ok=True)
    json.dump(p, open(f"{e}/params.json", "w"), indent=1)
    if not os.path.exists(f"{e}/DOMAIN/params_zone.json"):
        apply_zone5.apply(BASE, f"{e}/DOMAIN", {k: v for k, v in p.items() if k.endswith("_mult")}, ZONE)
    env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM_")}     # nested sbatch: no leaked SLURM_*
    jids = {}
    for y in YEARS:
        if os.path.exists(f"{e}/y{y}/status") and open(f"{e}/y{y}/status").read().strip() == "done": jids[y] = ""; continue
        if os.path.exists(f"{e}/y{y}/status"): os.remove(f"{e}/y{y}/status")
        gate(1)
        jids[y] = subprocess.run(["sbatch", "--parsable", "-J", f"wrfh_cal6_{tag}_{y}", f"{C}/run_season6.sh", e, y],
                                 capture_output=True, text=True, env=env).stdout.strip()
    return e, jids
def ended(j):
    if not j: return True
    if sh(f"squeue -h -j {j}").strip(): return False
    st = sh(f"sacct -n -X -j {j} -o State%30").split()
    return bool(st) and st[0] not in ("PENDING", "RUNNING", "REQUEUED", "RESIZING", "SUSPENDED")
def combine(sc):
    """Her score over the four station-years; objective = 1 - score."""
    if any("failed" in s for s in sc): return {"objective": 9.0, "seasons": sc}
    k = {key: v for s in sc for key, v in s["KGE"].items()}
    v = list(k.values()); mn, me = min(v), sum(v) / len(v)
    return {"objective": round(1 - (0.7 * mn + 0.3 * me), 5), "score": round(0.7 * mn + 0.3 * me, 5),
            "min_kge": round(mn, 5), "mean_kge": round(me, 5), "KGE": k, "seasons": sc}
def wait(evals):
    res = {}
    while len(res) < len(evals):
        for tag, (e, jids) in evals.items():
            if tag in res: continue
            sc, done = [], True
            for y, j in jids.items():
                st = open(f"{e}/y{y}/status").read().strip() if os.path.exists(f"{e}/y{y}/status") else ""
                if st == "done": sc.append(json.load(open(f"{e}/y{y}/score.json")))
                elif st.startswith("FAIL"): sc.append({"failed": y, "status": st})
                elif ended(j):
                    time.sleep(5); st = open(f"{e}/y{y}/status").read().strip() if os.path.exists(f"{e}/y{y}/status") else ""
                    if st == "done": sc.append(json.load(open(f"{e}/y{y}/score.json")))
                    else: sc.append({"failed": y, "status": st or "job ended without status"})
                else: done = False
            if done:
                res[tag] = combine(sc); json.dump(res[tag], open(f"{e}/score.json", "w"), indent=1)
        if len(res) < len(evals): time.sleep(60)
    return res
def logline(it, t, r, acc, p):
    return f"{it};{t};{r['objective']};{r.get('mean_kge', 'nan')};{acc};{json.dumps(p)}\n"
def main(n_iter=10, K=3):
    n_iter, K = int(n_iter), int(K); rng = random.Random(20261130)
    logf = f"{C}/dds_log.csv"; best = None; best_obj = None; done_iters = -1
    if os.path.exists(logf):
        for l in open(logf).read().splitlines()[1:]:
            it, tag, obj, mk, acc, par = l.split(";", 5); done_iters = max(done_iters, int(it))
            if acc == "1": best, best_obj = json.loads(par), float(obj)
        for it in range(1, done_iters + 1):           # replay the generator so a resume draws the same candidates
            for k in range(K): perturb(best or DEFAULT, it, n_iter, rng)
    else: open(logf, "w").write("iter;tag;objective;mean_kge;accepted;params\n")
    if best is None:
        c0 = {"it000_default": DEFAULT, "it000_c2best": C2BEST}
        r = wait({t: submit(t, p) for t, p in c0.items()}); w = min(r, key=lambda t: r[t]["objective"])
        for t in c0: open(logf, "a").write(logline(0, t, r[t], int(t == w), c0[t]))
        best, best_obj, done_iters = c0[w], r[w]["objective"], 0
        json.dump({"objective": best_obj, "params": best, "tag": w, "iter": 0}, open(f"{C}/best_params.json", "w"), indent=1)
        print("iteration 0", {t: r[t]["objective"] for t in r}, flush=True)
    for it in range(done_iters + 1, n_iter + 1):
        cands = {f"it{it:03d}_{k}": perturb(best, it, n_iter, rng) for k in range(K)}
        res = wait({t: submit(t, p) for t, p in cands.items()}); w = min(res, key=lambda t: res[t]["objective"])
        acc = res[w]["objective"] < best_obj
        for t in cands: open(logf, "a").write(logline(it, t, res[t], int(t == w and acc), cands[t]))
        if acc: best, best_obj = cands[w], res[w]["objective"]
        prev = json.load(open(f"{C}/best_params.json")) if os.path.exists(f"{C}/best_params.json") else {}
        json.dump({"objective": best_obj, "params": best, "tag": w if acc else prev.get("tag"), "iter": it},
                  open(f"{C}/best_params.json", "w"), indent=1)
        print(f"iter {it}: best {best_obj:.4f} ({w} {res[w]['objective']})", flush=True)
if __name__ == "__main__":
    main(*sys.argv[1:])
