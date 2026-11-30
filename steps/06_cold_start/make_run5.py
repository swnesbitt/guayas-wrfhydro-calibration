"""calib5 (copy of calib/make_full_run.py): full Guayas-domain cold-start run, Daule-Peripa on the WRF-RRI Hydro rule,
started as WRF-RRI Hydro's cold start (RRI_2017_case/config.json reservoir_v2, hindcast/code/ops_run_hc.py):
  useful storage S0_clim = 1830838667 m3 (init_storage_m3), init_level -1, NO init_hist (7-day inflow window empty).
Differences from make_full_run.py: build v5.4.0-spatial-rri2 (knows init_storage_m3), CHRTOUT off (stage 1 scores
LAKEOUT inflow; frxst_pts_out.txt keeps La Capilla), cold start only.

    python make_run5.py RUN_DIR START END DOMAIN_DIR FORCING_DIRS(comma)

Same physics settings as the calibration (DTRT_CH 300 s, DTRT_TER 30 s), lakes on, the rule-reservoir build
(build/v5.4.0-spatial-rri) and reservoir_rule.txt written into RUN_DIR with the model start as its clock origin.
INIT_LEVEL (m): reservoir level at the start (CELEC when available); omitted = the restart's lake level.
"""
import datetime as dt, glob, os, re, shutil, sys

W = "/data/elnino-ec/a/snesbitt/wrfhydro"
TPL = f"{W}/runs/spinup_2025090200"
EXE = f"{W}/build/v5.4.0-spatial-rri2/Run/wrf_hydro_NoahMP.exe"
S0_CLIM = 1830838667                       # m3, RRI reservoir_v2 S0_clim_m3
RULE = f"{W}/calib/rule/reservoir_rule.txt"


def setv(text, key, value, quote=False):
    v = f'"{value}"' if quote else str(value)
    new, n = re.subn(rf"^\s*!?\s*{key}\s*=.*$", f"{key} = {v}", text, flags=re.M)
    assert n >= 1, key
    return new


def main(run, start, end, domain, forcing_dirs):
    rst = None; init_level = None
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
                 ("RESTART_FREQUENCY_HOURS", kh)):   # restart at the end only (warm-forecast start)
        h = setv(h, k, v)
    if rst: h = setv(h, "RESTART_FILENAME_REQUESTED", f"{rst}/RESTART.{start}_DOMAIN2", True)
    open(f"{run}/namelist.hrldas", "w").write(h)
    y = open(f"{TPL}/hydro.namelist.cold").read()
    for k, v in (("rst_dt", kh * 60), ("CHRTOUT_DOMAIN", 0), ("outlake", 1), ("lake_option", 1), ("frxst_pts_out", 1),
                 ("out_dt", 60), ("DTRT_CH", 300), ("DTRT_TER", 30)):
        y = setv(y, k, v)
    if rst: y = setv(y, "RESTART_FILE", f"{rst}/HYDRO_RST.{s:%Y-%m-%d_%H}:00_DOMAIN1", True)
    open(f"{run}/hydro.namelist", "w").write(y)
    rule = open(RULE).read()
    rule = re.sub(r"^start_date .*$", f"start_date {s.year} {s.month:02d} {s.day:02d} {s.hour:02d}", rule, flags=re.M)
    rule = re.sub(r"^init_level .*$", f"init_level {init_level if init_level else -1}", rule, flags=re.M)
    assert "init_storage_m3" not in rule and "init_hist" not in rule
    rule = rule.rstrip("\n") + f"\ninit_storage_m3 {S0_CLIM}\n"
    open(f"{run}/reservoir_rule.txt", "w").write(rule)


if __name__ == "__main__":
    main(*sys.argv[1:])
