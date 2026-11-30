"""RRI flood_v3 daily reservoir loop, copied from ops_run.py hanasaki_v2() (RULE == 'flood_v3' branch), driven by a
daily natural-inflow series with the same Baba and ET0 climatologies as reservoir_rule.txt.  -> ref_out.csv"""
import math, numpy as np, pandas as pd
R = {}
for l in open("reservoir_rule.txt"):
    k, *v = l.split(); R[k] = [float(x) for x in v]
r0, b, rmin, rmax, hs, cs, win = R["rule"]; win = int(win); a_, b_, c_ = R["vcoef"]; C = R["capacity_m3"][0]; ke = R["k_evap"][0]
baba, et0 = R["baba_clim"], R["et0_clim"]
d = pd.read_csv("celec_daily.csv", parse_dates=["day"]).set_index("day")
lev = lambda S_: (-b_ + math.sqrt(b_ * b_ - 4 * a_ * (c_ - max(S_, 0.0) / 1e6))) / (2 * a_)
vol = lambda h: max((a_ * h * h + b_ * h + c_) * 1e6, 0.0)
area = lambda S_: (2 * a_ * lev(S_) + b_) * 1e6
S = min(vol(R["init_level"][0]), C); hist = []; out = []
for day, row in d.iterrows():
    i_n = row.dp_inflow_m3s if np.isfinite(row.dp_inflow_m3s) else 0.0
    i = i_n + baba[day.month - 1]; E = ke * et0[day.month - 1] / 1000 / 86400 * area(max(S, 0.0)); hist = (hist + [i])[-7:]
    h = lev(S); im = float(np.mean(hist[-win:]))
    r = min(max(r0 + b * im, rmin), rmax) + (cs * (h - hs) if h > hs else 0.0)
    S += (i - r - E) * 86400; sp = 0
    if S > C: r += (S - C) / 86400; S = C; sp = 1
    if S < 0: r = max(r + S / 86400, 0.0); S = 0.0
    out.append((day.date(), i_n, r, lev(S), sp))
pd.DataFrame(out, columns=["day", "inflow_nat", "release", "level_end", "spill"]).to_csv("ref_out.csv", index=False)
print("reference done", len(out), "days")
