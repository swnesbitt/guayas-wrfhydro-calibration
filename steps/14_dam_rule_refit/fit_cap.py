"""Capped-ceiling refits (2026-12-01, screen.py): flood_v4 with climatological targets (as fit_ksweep.py v4clim), the
release ceiling rmax FIXED at a cap, the level response fixed -- symmetric k = 20, or asymmetric k_up 20/50 above the
target with k_down 0 (never cut below it; asym.py) -- and r0 b rmin hs cs refit by leave-one-year-out exactly as
fit_ksweep.py (observed forcing, objective core.W, differential evolution 400 generations, 14 folds + 'all').
    python -I fit_cap.py NPROC   -> fits_cap.json  (variant names as in screen.py + '_fit')
"""
import json, os, sys, time
from multiprocessing import Pool
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import core as C, asym as A

B5 = [(0, 400), (0, 1.0), (0, 300), (80, 86.5), (0, 1500)]          # r0 b rmin hs cs  (rmax fixed)
CAPS = [344.0, 375.0, 410.0]
KS = [("k20", 20.0, 20.0), ("asym_u20", 20.0, 0.0), ("asym_u50", 50.0, 0.0)]
_P = {}


def fit_one(args):
    from scipy.optimize import differential_evolution
    (name, ku, kd), cap, held = args
    df = C.load("ops"); train = [y for y in C.YEARS if y != held]
    key = (name, cap, held); _P[key] = C.Pack(df, train, "obs")
    tr = df[df.index.map(lambda t: any(C.season_days(y)[0] <= t <= C.season_days(y)[1] for y in train))]
    tclim = [float(v) for v in tr.lev.groupby(tr.index.month).mean().reindex(range(1, 13)).values]

    def params(x):
        p = dict(r0=x[0], b=x[1], rmin=x[2], rmax=cap, hs=x[3], cs=x[4], window=7, tgt=tclim)
        if ku == kd: p["k"] = ku
        else: p["k_up"] = ku; p["k_down"] = kd
        return p

    def obj(x):
        p = params(x)
        if p["rmin"] > p["rmax"]: return 10.0
        return C.objective_from(A.eval_pack(p, _P[key]))
    t0 = time.time()
    r = differential_evolution(obj, B5, maxiter=400, popsize=15, tol=1e-7, seed=11 + (held if isinstance(held, int) else 0),
                               polish=False, init="sobol", mutation=(0.5, 1.0), recombination=0.7)
    p = params(r.x)
    p = {a: (float(v) if not isinstance(v, list) else [float(u) for u in v]) for a, v in p.items()}
    v = f"{name}_cap{cap:.0f}_fit"
    print(f"{v} held {held}: obj {r.fun:.4f} {time.time() - t0:.0f}s", flush=True)
    return dict(variant=v, held=held, obj_train=float(r.fun), params=p)


if __name__ == "__main__":
    jobs = [(k, c, h) for k in KS for c in CAPS for h in C.YEARS + ["all"]]
    with Pool(int(sys.argv[1])) as pool:
        res = pool.map(fit_one, jobs, chunksize=1)
    json.dump(res, open(f"{D}/fits_cap.json", "w"), indent=1)
