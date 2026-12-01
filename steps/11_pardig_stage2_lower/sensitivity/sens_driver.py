"""calib5/sensitivity driver: build rri3 (gated), then submit the sensitivity seasons, production first.
Gate (as dds5.py / dds5_lower.py, plus wrfh_ctl): nothing is submitted while any snesbitt production job is pending on
`node` (Dependency/BeginTime holds don't count); at most 4 wrfh_sens_* jobs exist; and the snesbitt node jobs that are
running or eligible-pending stay below the association's 20 (so ours never queue on AssocMaxJobsLimit ahead of
production).  `node` only, snesbitt-group, SLURM_* stripped from the nested sbatch.  Resumable: a run whose
y<Y>/status is "done" is skipped.
    nohup python -I -u sens_driver.py > logs/driver.log 2>&1 &   (pid -> logs/driver.pid)
"""
import os, subprocess, sys, time
W = "/data/elnino-ec/a/snesbitt/wrfhydro"; SD = f"{W}/calib5/sensitivity"; DOM = f"{SD}/domains"
PROD = ("rri_ec", "rri_post", "mpas_post", "mpasvec", "mpas_clean", "wrfdatos", "tablero", "ensview", "veccycle", "wrfh_ctl")
MAXSENS, NODECAP = 4, 20
EXE3 = f"{W}/build/v5.4.0-spatial-rri3/Run/wrf_hydro_NoahMP.exe"
# name, domain, build, cc, rel, years
RUNS = [("base", "best_it002_0", "rri2", 0, 0, ("2019", "2023")),
        ("cc_lower", "cc_lower_q1100", "rri2", 1, 0, ("2019", "2023")),
        ("base_rri3", "best_it002_0", "rri3", 0, 0, ("2019",)),          # regression: must equal base
        ("obsrel", "best_it002_0", "rri3", 0, 1, ("2019", "2023")),
        ("cc_all", "cc_all_q1100", "rri2", 1, 0, ("2019", "2023")),
        ("cc_lower_q550", "cc_lower_q550", "rri2", 1, 0, ("2019", "2023"))]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("SLURM_")}


def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True).stdout
def log(*a): print(time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime()), *a, flush=True)
def is_prod(n): return n in PROD or n.endswith("_pre_ec2")


def gate_ok():
    rows = [l.split("|", 2) for l in sh("squeue -u snesbitt -h -p node -o '%j|%T|%R'").splitlines() if l.count("|") == 2]
    if any(is_prod(j) and t == "PENDING" and "Dependency" not in r and "BeginTime" not in r for j, t, r in rows):
        return False, "production pending"
    sens = len([1 for l in sh("squeue -u snesbitt -h -o '%j'").split() if l.startswith("wrfh_sens")])
    if sens >= MAXSENS: return False, f"{sens} sens jobs"
    busy = sum(1 for j, t, r in rows if t == "RUNNING" or (t == "PENDING" and "Dependency" not in r
                                                          and "BeginTime" not in r and "JobHeld" not in r))
    if busy + 1 > NODECAP: return False, f"{busy} node jobs"
    return True, ""


def wait_gate():
    last = ""
    while True:
        ok, why = gate_ok()
        if ok: return
        if why != last: log("gate:", why); last = why
        time.sleep(90)


def submit(args, name):
    wait_gate()
    j = subprocess.run(["sbatch", "--parsable", "-J", name] + args, capture_output=True, text=True, env=ENV)
    log("submitted", name, j.stdout.strip(), j.stderr.strip()); time.sleep(5)
    return j.stdout.strip()


def ended(j):
    if sh(f"squeue -h -j {j}").strip(): return False
    st = sh(f"sacct -n -X -j {j} -o State%30").split()
    return bool(st) and st[0] not in ("PENDING", "RUNNING", "REQUEUED", "RESIZING", "SUSPENDED")


def main():
    bj = sh("squeue -u snesbitt -h -n wrfh_sens_build_rri3 -o %i").split()
    if not os.path.exists(EXE3):
        bj = bj[0] if bj else submit([f"{W}/build/build_rri3.sh"], "wrfh_sens_build_rri3")
        log("rri3 build job", bj)
    else: bj = ""
    todo = [(n, d, b_, c, r, y) for n, d, b_, c, r, ys in RUNS for y in ys
            if not (os.path.exists(f"{SD}/runs/{n}/y{y}/status") and open(f"{SD}/runs/{n}/y{y}/status").read().strip() == "done")]
    todo.sort(key=lambda x: x[2] == "rri3")            # rri2 runs first; rri3 runs only once the build exists
    jobs = {}
    for name, dom, bld, cc, rel, y in todo:
        if bld == "rri3":
            while bj and not ended(bj): time.sleep(60)
            if not os.access(EXE3, os.X_OK): log("rri3 build FAILED, skipping", name, y); continue
        e = f"{SD}/runs/{name}"; os.makedirs(e, exist_ok=True)
        jobs[(name, y)] = submit([f"{SD}/run_sens.sh", e, y, f"{DOM}/{dom}", bld, str(cc), str(rel)], f"wrfh_sens_{name}_{y}")
    while not all(ended(j) for j in jobs.values()): time.sleep(120)
    for (name, y) in jobs:
        st = f"{SD}/runs/{name}/y{y}/status"
        log(name, y, open(st).read().strip() if os.path.exists(st) else "no status")
    log("all done")


if __name__ == "__main__":
    main()
