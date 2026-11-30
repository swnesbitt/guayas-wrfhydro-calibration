"""calib6 (copy of calib5/make_run5.py): full Guayas-domain cold-start run for Deffi Putri's 2002/2003 RRI calibration.

    python make_run6.py RUN_DIR START END DOMAIN_DIR FORCING_DIRS(comma) RES_F0

Same as make_run5 (build v5.4.0-spatial-rri2, DTRT_CH 300 s, DTRT_TER 30 s, lakes on, CHRTOUT off, LAKEOUT hourly,
frxst_pts_out.txt hourly with La Capilla = link 2328 and Vinces = link 2432, cold start) except the reservoir:

Daule-Peripa runs Deffi's v3 (RRI_v3_2002_2003/eval_one.py hanasaki()) reservoir, not the flood_v3 rule:
  Hanasaki (2006) non-irrigation rule, C = 6.0e9 m3, Im = 176 m3/s, c_r = C / (Im 365.25 d) = 1.08 >= 0.5, so
  release R = k Im with k = S0 / (0.85 C) fixed at the start, S0 = res_f0 C; no evaporation; no Baba transfer;
  spill when S > C; release cut when S < 0.05 C.  (Her w4_c09: res_f0 0.3098 -> R = 64.14 m3/s every day of both
  years, no spill: runs/w4_c09/y200{2,3}/reservoir.json.)
It is written for the existing rule module (module_rule_reservoir.F90, no rebuild) with S counted above 0.05 C:
  rule  R 0 R R 1e4 0 7      (r0 = r_min = r_max = R, b_rel = 0, no level spill term)
  capacity_m3  0.95 C        (S > C  <->  S' > 0.95 C: same spill)
  init_storage_m3  S0 - 0.05 C   (the module floors S' at 0 with R = max(R + S'/dt, 0): her 5 % floor)
  baba_clim 0 x 12, k_evap 0
vcoef stays (it only maps storage to the reported level).
"""
import datetime as dt, glob, os, re, shutil, sys

W = "/data/elnino-ec/a/snesbitt/wrfhydro"
TPL = f"{W}/runs/spinup_2025090200"
EXE = f"{W}/build/v5.4.0-spatial-rri2/Run/wrf_hydro_NoahMP.exe"
RULE = f"{W}/calib/rule/reservoir_rule.txt"
CAP, IM = 6.0e9, 176.0                           # RRI_v3_2002_2003/config.json reservoir capacity_m3, mean_inflow_m3s


def hanasaki_release(f0):
    cr = CAP / (IM * 365.25 * 86400.0); assert cr >= 0.5
    return f0 * CAP / (0.85 * CAP) * IM


def setv(text, key, value, quote=False):
    v = f'"{value}"' if quote else str(value)
    new, n = re.subn(rf"^\s*!?\s*{key}\s*=.*$", f"{key} = {v}", text, flags=re.M)
    assert n >= 1, key
    return new


def main(run, start, end, domain, forcing_dirs, f0):
    f0 = float(f0)
    s = dt.datetime.strptime(start, "%Y%m%d%H"); e = dt.datetime.strptime(end, "%Y%m%d%H")
    kh = int((e - s).total_seconds() // 3600)
    os.makedirs(f"{run}/FORCING", exist_ok=True)
    for f in glob.glob(f"{TPL}/*.TBL"): shutil.copy(f, run)
    for name, target in (("wrf_hydro.exe", EXE), ("DOMAIN", domain)):
        p = os.path.join(run, name)
        if os.path.islink(p) or os.path.exists(p): os.remove(p)
        os.symlink(target, p)
    for d in forcing_dirs.split(","):
        for f in glob.glob(f"{d}/*.LDASIN_DOMAIN1"):
            t = os.path.join(run, "FORCING", os.path.basename(f))
            if not os.path.exists(t): os.symlink(f, t)
    h = open(f"{TPL}/namelist.hrldas.cold").read()
    for k, v in (("START_YEAR", s.year), ("START_MONTH", f"{s.month:02d}"), ("START_DAY", f"{s.day:02d}"),
                 ("START_HOUR", f"{s.hour:02d}"), ("KHOUR", kh), ("OUTPUT_TIMESTEP", 86400),
                 ("RESTART_FREQUENCY_HOURS", kh)):
        h = setv(h, k, v)
    open(f"{run}/namelist.hrldas", "w").write(h)
    y = open(f"{TPL}/hydro.namelist.cold").read()
    for k, v in (("rst_dt", kh * 60), ("CHRTOUT_DOMAIN", 0), ("outlake", 1), ("lake_option", 1), ("frxst_pts_out", 1),
                 ("out_dt", 60), ("DTRT_CH", 300), ("DTRT_TER", 30)):
        y = setv(y, k, v)
    open(f"{run}/hydro.namelist", "w").write(y)
    R = hanasaki_release(f0)
    rule = open(RULE).read()
    rule = re.sub(r"^start_date .*$", f"start_date {s.year} {s.month:02d} {s.day:02d} {s.hour:02d}", rule, flags=re.M)
    rule = re.sub(r"^rule .*$", f"rule {R:.6f} 0 {R:.6f} {R:.6f} 10000 0 7", rule, flags=re.M)
    rule = re.sub(r"^capacity_m3 .*$", f"capacity_m3 {0.95 * CAP:.1f}", rule, flags=re.M)
    rule = re.sub(r"^k_evap .*$", "k_evap 0", rule, flags=re.M)
    rule = re.sub(r"^baba_clim .*$", "baba_clim " + " ".join(["0"] * 12), rule, flags=re.M)
    rule = re.sub(r"^init_level .*$", "init_level -1", rule, flags=re.M)
    assert "init_storage_m3" not in rule and "init_hist" not in rule
    rule = rule.rstrip("\n") + f"\ninit_storage_m3 {f0 * CAP - 0.05 * CAP:.0f}\n"
    rule += f"# calib6: Deffi v3 Hanasaki, res_f0 {f0:.6f}, S0 {f0 * CAP:.0f} m3 total, constant release {R:.4f} m3/s\n"
    open(f"{run}/reservoir_rule.txt", "w").write(rule)


if __name__ == "__main__":
    main(*sys.argv[1:7])
