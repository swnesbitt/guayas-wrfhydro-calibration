"""La Capilla estimate without new WRF-Hydro runs:  Q_cap_new(t) ~= Q_cap_rule(t) + sum_k w_k [R_new(t-k) - R_rule(t-k)]
Q_cap_rule and R_rule = the it010_0 validation run with the dam on the current rule (validation_dds3/it010_0_rule),
local days.  The lag kernel w_0..w_3 is fitted by least squares on the pairs of runs that differ ONLY in the dam release
(it010_0 rule vs it010_0 observed release, same parameters/forcing), and checked by predicting the observed-release run.
"""
import os, sys
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
C5 = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5"; V = f"{C5}/validation_dds3"
sys.path.insert(0, C5)
from score5 import local_daily, metrics as m5           # noqa: E402
from score5_lower import capilla as cap_raw              # noqa: E402
import core as C                                         # noqa: E402

YRS = [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]
CAL = {2019, 2021, 2023, 2025}
NK = 4


def rundir(kind, y):
    if kind == "rule": return f"{V}/it010_0_rule/y{y}"
    return f"{C5}/evals3/it010_0/y{y}" if y in CAL else f"{V}/it010_0_obsrel/y{y}"


def load_run(kind, y):
    d = rundir(kind, y)
    q = local_daily(cap_raw(d)).rename("cap")
    dl = pd.read_csv(f"{d}/daily.csv", index_col=0, parse_dates=True)
    return pd.concat([q, dl], axis=1)


def lagmat(x, nk=NK):
    return np.column_stack([np.r_[np.full(k, np.nan), x[:len(x) - k]] for k in range(nk)])


def fit_kernel():
    X, Y = [], []
    for y in YRS:
        a, b = load_run("rule", y), load_run("obsrel", y)
        j = pd.concat([a.cap.rename("c0"), b.cap.rename("c1"), a.sim_release.rename("r0"), b.sim_release.rename("r1")],
                      axis=1).loc[f"{y}-01-01":f"{y}-05-31"]
        L = lagmat((j.r1 - j.r0).values); ok = np.isfinite(L).all(1) & np.isfinite((j.c1 - j.c0).values)
        X.append(L[ok]); Y.append((j.c1 - j.c0).values[ok])
    X, Y = np.vstack(X), np.concatenate(Y)
    w, *_ = np.linalg.lstsq(X, Y, rcond=None)
    r2 = 1 - ((Y - X @ w) ** 2).sum() / ((Y - Y.mean()) ** 2).sum()
    return w, r2


def estimate(y, r_new, w, window=None):
    """r_new: daily release Series (local days) covering Jan-May (+ 3 days before).  Returns Series Q_cap_est."""
    a = load_run("rule", y)
    j = pd.concat([a.cap, a.sim_release.rename("r0"), r_new.rename("r1")], axis=1)
    dr = (j.r1 - j.r0).fillna(0.0).values
    return (j.cap + lagmat(dr) @ w).rename("cap_est") if True else None


def obs_cap():
    c = pd.read_csv(C.CELEC, parse_dates=["date"]).set_index("date"); return c.Q_lacapilla


def kge(o, s, a, b):
    j = pd.concat([o.rename("o"), s.rename("s")], axis=1).loc[a:b].dropna()
    return m5(j.o, j.s)["kge"]


def check(w):
    """Predict the observed-release run from the rule run + kernel; compare its La Capilla KGE with the actual."""
    oc = obs_cap(); rows = []
    for y in YRS:
        b = load_run("obsrel", y); a = load_run("rule", y)
        est = estimate(y, b.sim_release, w)
        a0, a1 = f"{y}-01-01", f"{y}-05-31"
        rows.append(dict(year=y, kge_rule=kge(oc, a.cap, a0, a1), kge_obsrel_actual=kge(oc, b.cap, a0, a1),
                         kge_obsrel_estimated=kge(oc, est, a0, a1)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    w, r2 = fit_kernel(); print("kernel", w.round(3), "sum", w.sum().round(3), "R2", round(r2, 3))
    print(check(w).round(3).to_string(index=False))
