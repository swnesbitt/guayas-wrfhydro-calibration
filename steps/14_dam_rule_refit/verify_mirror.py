"""Verify the numba mirror (rule_mirror.py) against the compiled Fortran standalone driver.
 1. current rule, the calib/rule regression forcing (calib/rule/celec_daily.csv, CELEC total inflow + baba_clim, as
    the 27 Nov check) vs calib/rule/fortran_out.csv (module as built in rri/rri2/rri3).
 2. current rule, natural-inflow forcing (CELEC inflow - transfer_from_baba), test_driver re-run in fortran_check/.
 3. flood_v4 (refit file) vs fortran_check/test_driver_v4 (module_rule_reservoir_v4.F90, standalone only), if built.
    python -I verify_mirror.py
"""
import os, subprocess, sys
import numpy as np, pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import rule_mirror as M
CELEC = "/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv"
FC = f"{D}/fortran_check"


def read_rule(path):
    R = {}
    for l in open(path):
        if l.strip(): k, *v = l.split(); R[k] = [float(x) for x in v]
    p = dict(zip(["r0", "b", "rmin", "rmax", "hs", "cs", "window"], R["rule"]))
    if "level_response" in R: p["k"] = R["level_response"][0]
    if "level_response_monthly" in R: p["kmon"] = R["level_response_monthly"]
    if "target_level" in R: p["tgt"] = R["target_level"]
    return p, R


def compare(tag, fout, days, inflow, p, S0):
    f = pd.read_csv(fout, skipinitialspace=True)
    r, h, sp, fl = M.run(p, days, inflow, S0)
    dr = np.abs(f.release.values - r); dh = np.abs(f.level_end.values - h)
    print(f"{tag}: n={len(f)} max|release diff| {dr.max():.2e} m3/s  max|level diff| {dh.max():.2e} m  "
          f"spill days {int(sp.sum())}")
    return dr.max(), dh.max()


def main():
    out = {}
    # 1. regression forcing
    c = pd.read_csv(f"{D}/../../calib/rule/celec_daily.csv", parse_dates=["day"])
    p, R = read_rule(f"{D}/../../calib/rule/reservoir_rule.txt")
    days = pd.DatetimeIndex(c.day); q = c.dp_inflow_m3s.fillna(0).values
    mon = days.month.values
    out["v3_regression"] = compare("v3, calib/rule forcing (total+baba_clim)", f"{D}/../../calib/rule/fortran_out.csv",
                                   days, q + M.BABA[mon - 1], p, M.vol(R["init_level"][0]))
    # 2. natural inflow forcing, re-run the binary
    cel = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date")
    nat = (cel.inflow - cel.transfer_from_baba.fillna(0)).clip(lower=0)
    pd.DataFrame({"day": cel.index.strftime("%Y-%m-%d"), "dp_inflow_m3s": nat.round(4).values, "x": 0}).to_csv(
        f"{FC}/celec_daily.csv", index=False)
    env = dict(os.environ, WRFH_RES_RULE_FILE=f"{FC}/reservoir_rule.txt")
    subprocess.run([f"{FC}/test_driver"], cwd=FC, env=env, check=True, capture_output=True)
    out["v3_natural"] = compare("v3, natural inflow", f"{FC}/fortran_out.csv", cel.index,
                                nat.round(4).values + M.BABA[cel.index.month.values - 1], p, M.vol(71.101))
    # 3. flood_v4
    if os.path.exists(f"{FC}/test_driver_v4") and os.path.exists(f"{FC}/reservoir_rule_v4test.txt"):
        p4, R4 = read_rule(f"{FC}/reservoir_rule_v4test.txt")
        env = dict(os.environ, WRFH_RES_RULE_FILE=f"{FC}/reservoir_rule_v4test.txt")
        subprocess.run([f"{FC}/test_driver_v4"], cwd=FC, env=env, check=True, capture_output=True)
        out["v4_natural"] = compare("v4 test file, natural inflow", f"{FC}/fortran_out.csv", cel.index,
                                    nat.round(4).values + M.BABA[cel.index.month.values - 1], p4,
                                    M.vol(R4["init_level"][0]))
    pd.DataFrame(out, index=["max_release_diff_m3s", "max_level_diff_m"]).T.to_csv(f"{D}/verify_mirror.csv")


if __name__ == "__main__":
    main()
