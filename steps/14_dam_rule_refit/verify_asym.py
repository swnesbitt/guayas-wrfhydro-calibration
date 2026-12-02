"""level_response_below (src_rri4 rebuild, 2026-12-01): the new module in the hourly standalone driver
(fortran_check/test_driver_rri4asym, build flags) vs asym.py, natural inflow 2013-2026 (fortran_check/asymcheck/).
Byte-identity of the files WITHOUT the key against the previous module (test_driver_rri4old) is checked by md5 there.
    python -I verify_asym.py -> verify_asym.csv
"""
import os, sys
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import rule_mirror as M, asym as A
CK = f"{D}/fortran_check/asymcheck"


def read_rule(path):
    R = {}
    for l in open(path):
        if l.strip(): k, *v = l.split(); R[k] = v
    f = lambda k: [float(x) for x in R[k]]
    p = dict(zip(["r0", "b", "rmin", "rmax", "hs", "cs", "window"], f("rule")))
    ok_t = "target_level" in R
    if ok_t: p["tgt"] = f("target_level")
    k = float(R["level_response"][0]) if ("level_response" in R and ok_t) else 0.0
    try: kb = float(R["level_response_below"][0]) if ok_t else None
    except (KeyError, ValueError): kb = None
    if kb is None: p["k"] = k
    else: p["k_up"] = k; p["k_down"] = kb
    return p, R


def main():
    c = pd.read_csv(f"{CK}/celec_daily.csv", parse_dates=["day"])
    days = pd.DatetimeIndex(c.day); q = c.dp_inflow_m3s.fillna(0).values + M.BABA[days.month.values - 1]
    out = {}
    for tag in sys.argv[1:] or ["k20", "k142", "a_u50_cap410", "a_u20", "a_u30_d7", "a_below_only", "g_below_garbled",
                                "g_below_no_target", "v4cap"]:
        p, R = read_rule(f"{CK}/{tag}.txt")
        f = pd.read_csv(f"{CK}/asym_{tag}.csv", skipinitialspace=True)
        r, h, sp, fl = A.run(p, days, q, M.vol(float(R["init_level"][0])))
        dr = np.abs(f.release.values - r); dh = np.abs(f.level_end.values - h)
        out[tag] = dict(n=len(f), max_release_diff_m3s=dr.max(), mean_release_diff_m3s=dr.mean(), max_level_diff_m=dh.max(),
                        pass_0p1=bool(dr.max() < 0.1))
        print(tag, {k: (round(v, 7) if isinstance(v, float) else v) for k, v in out[tag].items()})
    pd.DataFrame(out).T.to_csv(f"{D}/verify_asym.csv")


if __name__ == "__main__":
    main()
