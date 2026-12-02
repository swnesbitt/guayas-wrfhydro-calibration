"""Robustness sweep: flood_v4 with climatological targets (v4clim) and the level response k FIXED at a series of
values; r0 b rmin rmax hs cs refit by LOYO exactly as fit.py.  A large k tracks CELEC's levels best with observed
inflow but passes the model's inflow-timing errors straight into the release; this maps the trade-off.
    python -I fit_ksweep.py NPROC          -> fits_ksweep.json  (one k all year)
    python -I fit_ksweep.py NPROC split    -> fits_ksplit.json  (k_wet Jan-May, k_dry Jun-Dec)
"""
import json, os, sys
from multiprocessing import Pool
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import core as C, fit as F

KS = [0, 10, 20, 40, 70]
KSPLIT = [(kw, kd) for kd in (70, 142) for kw in (0, 10, 20)]


def fit_one(args):
    from scipy.optimize import differential_evolution
    import time
    k, held = args
    df = C.load("ops"); train = [y for y in C.YEARS if y != held]
    key = (k, held); F._P[key] = C.Pack(df, train, "obs")
    tr = df[df.index.map(lambda t: any(C.season_days(y)[0] <= t <= C.season_days(y)[1] for y in train))]
    tclim = tr.lev.groupby(tr.index.month).mean().reindex(range(1, 13)).values

    def params(x):
        p = F.unpack(list(x) + [0.0], "v4clim", tclim)
        if isinstance(k, tuple): p.pop("k"); p["k_wet"], p["k_dry"] = float(k[0]), float(k[1])
        else: p["k"] = float(k)
        return p

    def obj(x):
        p = params(x)
        if p["rmin"] > p["rmax"]: return 10.0
        return C.objective_from(C.eval_pack(p, F._P[key]))
    t0 = time.time()
    r = differential_evolution(obj, F.B6, maxiter=400, popsize=15, tol=1e-7, seed=7 + (held if isinstance(held, int) else 0),
                               polish=False, init="sobol", mutation=(0.5, 1.0), recombination=0.7)
    p = params(r.x)
    p = {a: (float(v) if not isinstance(v, list) else [float(u) for u in v]) for a, v in p.items()}
    print(f"k={k} held {held}: obj {r.fun:.4f} {time.time() - t0:.0f}s", flush=True)
    name = f"v4clim_kw{k[0]}_kd{k[1]}" if isinstance(k, tuple) else f"v4clim_k{k}"
    return dict(variant=name, held=held, obj_train=float(r.fun), params=p)


if __name__ == "__main__":
    split = len(sys.argv) > 2 and sys.argv[2] == "split"
    jobs = [(k, h) for k in (KSPLIT if split else KS) for h in C.YEARS + ["all"]]
    with Pool(int(sys.argv[1])) as pool:
        res = pool.map(fit_one, jobs, chunksize=1)
    json.dump(res, open(f"{D}/fits_ksplit.json" if split else f"{D}/fits_ksweep.json", "w"), indent=1)
