"""Step 2: refit the Daule-Peripa rule with leave-one-year-out cross-validation (offline mirror, observed forcing).
Variants:
  v3refit  current flood_v3 form, r0 b rmin rmax hs cs refit (window 7)
  v4clim   flood_v4 with target levels FIXED to the training years' monthly mean observed level; r0 b rmin rmax hs cs k
  v4       flood_v4, target levels fitted too (12) + r0 b rmin rmax hs cs k
Objective (core.W): 0.35 level RMSE/2 m + 0.35 (1 - KGE 7-day release) + 0.20 (1 - CSI spill weeks) + 0.10 (1 - KGE
daily release), season means over full water years, initial storage = observed (isolates the rule).
Folds: each of the 14 seasons held out; plus 'all' (fit on every season -> the candidate rule file).
    python -I fit.py [NPROC]  -> fits.json
"""
import json, os, sys, time
import numpy as np
from multiprocessing import Pool
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import core as C

B6 = [(0, 400), (0, 1.0), (0, 300), (250, 1100), (80, 86.5), (0, 1500)]
NAMES6 = ["r0", "b", "rmin", "rmax", "hs", "cs"]


def unpack(x, variant, tclim):
    p = dict(zip(NAMES6, x[:6])); p["window"] = 7
    if variant == "v3refit": p["k"] = 0.0
    elif variant == "v4clim": p["k"] = x[6]; p["tgt"] = list(tclim)
    else: p["k"] = x[6]; p["tgt"] = list(x[7:19])
    return p


def bounds(variant):
    if variant == "v3refit": return B6
    if variant == "v4clim": return B6 + [(0, 300)]
    return B6 + [(0, 300)] + [(68, 86)] * 12


_P = {}


def obj(x, variant, tclim, key):
    p = unpack(x, variant, tclim)
    if p["rmin"] > p["rmax"]: return 10.0 + (p["rmin"] - p["rmax"]) / 100
    return C.objective_from(C.eval_pack(p, _P[key]))


def fit_one(args):
    from scipy.optimize import differential_evolution
    variant, held = args
    df = C.load("ops")
    train = [y for y in C.YEARS if y != held]
    key = (variant, held); _P[key] = C.Pack(df, train, "obs")
    tr = df[df.index.map(lambda t: any(C.season_days(y)[0] <= t <= C.season_days(y)[1] for y in train))]
    tclim = tr.lev.groupby(tr.index.month).mean().reindex(range(1, 13)).values
    t0 = time.time()
    r = differential_evolution(obj, bounds(variant), args=(variant, tclim, key), maxiter=400, popsize=15, tol=1e-7,
                               seed=42 + (held if isinstance(held, int) else 0), polish=False, init="sobol",
                               mutation=(0.5, 1.0), recombination=0.7)
    p = unpack(r.x, variant, tclim)
    p = {k: (float(v) if not isinstance(v, list) else [float(u) for u in v]) for k, v in p.items()}
    print(f"{variant} held {held}: obj {r.fun:.4f}  nfev {r.nfev}  {time.time() - t0:.0f}s", flush=True)
    return dict(variant=variant, held=held, obj_train=float(r.fun), params=p, nfev=int(r.nfev))


def main():
    npr = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    jobs = [(v, h) for v in ("v3refit", "v4clim", "v4") for h in C.YEARS + ["all"]]
    with Pool(npr) as pool:
        res = pool.map(fit_one, jobs, chunksize=1)
    json.dump(res, open(f"{D}/fits.json", "w"), indent=1)


if __name__ == "__main__":
    main()
