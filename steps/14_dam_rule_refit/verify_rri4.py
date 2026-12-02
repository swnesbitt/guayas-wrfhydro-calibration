"""rri4 standalone checks (2026-12-01): the build-copy module (src_rri4, = build v5.4.0-spatial-rri4) in the hourly
test driver (fortran_check/test_driver_rri4, compiled with the build's flags) vs the numba mirror, natural inflow
2013-2026, for the k20 refit and the k142 file.  Outputs in fortran_check/rri4check/ (run by hand beforehand).
    python -I verify_rri4.py  -> verify_rri4.csv
"""
import os, sys
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import rule_mirror as M
from verify_mirror import read_rule
CK = f"{D}/fortran_check/rri4check"
c = pd.read_csv(f"{CK}/celec_daily.csv", parse_dates=["day"])
days = pd.DatetimeIndex(c.day); q = c.dp_inflow_m3s.fillna(0).values + M.BABA[days.month.values - 1]
out = {}
for tag, rule in (("k20", "reservoir_rule_refit.txt"), ("k142", "reservoir_rule_refit_k142.txt")):
    p, R = read_rule(f"{D}/{rule}")
    f = pd.read_csv(f"{CK}/rri4_{tag}.csv", skipinitialspace=True)
    r, h, sp, fl = M.run(p, days, q, M.vol(R["init_level"][0]))
    dr = np.abs(f.release.values - r); dh = np.abs(f.level_end.values - h)
    out[tag] = dict(n=len(f), max_release_diff_m3s=dr.max(), mean_release_diff_m3s=dr.mean(), max_level_diff_m=dh.max(),
                    pass_0p1=bool(dr.max() < 0.1))
    print(tag, out[tag])
pd.DataFrame(out).T.to_csv(f"{D}/verify_rri4.csv")
