"""ROUND 5 + v4cap HINDCAST from 2026-10-01 for Deffi's RRI coupling (RESEARCH ONLY; nothing published).

Rebuilt 2026-12-04 on Steve's instruction: round 5 + v4cap beat calib5 + v4cap on the 10-season validation (all-10 KGE
0.622 vs 0.540, calib5/validation_dds3/RESULTS.md "Update 2026-12-04"); calib5 dropped.  Copy of
ops_shadow_c5v4/hindcast.py (calib5 version, paused) with the domain switched to production's round 5 (ops common.DOMAIN =
calib4/domains/full_pd_c4r5); build rri4 + v4cap rule as in ops/switch_v4cap.sh.  Text below from the calib5 version.

Steve approved 2026-12-04: a continuous hourly WRF-Hydro record from 1 Oct with the setup production would use, and the
ensemble member forecasts of every 00/12Z cycle that still has wrfout.  Same domain/build/rule as the shadow chain
(this copy: ops common.DOMAIN round 5, build rri4, ops/rule/reservoir_rule_v4cap.txt).

Analysis (hindcast/analysis):
  seg 1  2025-11-23 00Z (runs/spinup_2025090200 restart) -> 2026-10-01 00Z, CHRTOUT off, one restart at the end
  seg 2  2026-10-01 00Z -> newest production analysis day, CHRTOUT hourly, RESTART + HYDRO_RST every 24 h at 00Z
  rain   forcing/pardigreg22_2026 through 2026-11-28 00Z (regional gauge-scaled PARDIG, the calib5 forcing), then
         ops/analysis/forcing (the OPS gauge-scaled PARDIG, not pardigreg)
  flow/<YYYYMMDD>.npz  q [24, 3128] float32, hours_ending (ops format); lake/<YYYYMMDD>.npz inflow/outflow/level hourly
  restarts/  every daily 00Z restart, kept
Members (hindcast/cycles/<C>/<M>/flow.npz, lake.npz, done.json): every 00/12Z cycle from 2026100100 whose members have
  wrfout_d02 in wrf_ec2/ens/fcsts (or the operational <DRV>-ARG tree); the members that actually ran (MPAS ones where
  mpas2wrf output exists).  Start = ops rundir.forecast_start (RRI's start rule; before RRI's live analyses existed that
  is the cycle's 00Z), state = hindcast analysis restart there, Daule-Peripa = RRI analysis state when RRI had one, else
  the restart's own level (as production's fallback).  Rain: QM with ops/qm/qm_pooled_current.npz, a table built AFTER
  the fact (October forecasts are corrected with a table that saw later data).  Horizon: min(82 h, the member's wrfout).

    hindcast.py analysis             (job) both analysis segments + npz conversion
    hindcast.py scan | gate          controller helpers (exit 0 = due / may submit)
    hindcast.py work                 (job) claim and run due members until none left or STOP
    hindcast.py plan                 print cycles, members, skips
    hindcast.py sanity               La Capilla daily means vs production analysis archive
"""
import sys
import argparse, datetime as dt, json, os, shutil, subprocess, time, traceback, hashlib
from pathlib import Path
import numpy as np, pandas as pd, netCDF4 as nc

OPS = Path("/data/elnino-ec/a/snesbitt/wrfhydro/ops")
sys.path.insert(0, str(OPS))
import common as P                           # noqa: E402  (production, read-only)
import rundir, forcing, rain as RN           # noqa: E402

HC = Path("/data/elnino-ec/a/snesbitt/wrfhydro/hindcast_r5v4cap")
SH = HC
C5 = Path("/data/elnino-ec/a/snesbitt/wrfhydro/ops_shadow_c5v4/hindcast")      # calib5 hindcast (comparison, read-only)
DOM5 = P.W / "calib4/domains/full_pd_c4r5"                                      # round 5 (name kept from the calib5 copy)
assert DOM5.resolve() == P.DOMAIN.resolve(), "round-5 domain is no longer ops common.DOMAIN"
EXE4 = P.W / "build/v5.4.0-spatial-rri4/Run/wrf_hydro_NoahMP.exe"
RULE4 = OPS / "rule/reservoir_rule_v4cap.txt"
RULE_MD5 = "a16bbddf3a48a4cc9d9294599fb5447c"
QMF = OPS / "qm/qm_pooled_current.npz"
REG = "pardigreg22_2026"
ANA = HC / "analysis"; RST = ANA / "restarts"; FLOW = ANA / "flow"; LAKE = ANA / "lake"
CYC, LOG, ST = HC / "cycles", HC / "logs", HC / "state"
SEED_T = dt.datetime(2025, 11, 23); SEED_DIR = P.W / "runs/spinup_2025090200"
T_OCT = dt.datetime(2026, 10, 1)
FIRST_CYCLE = "2026100100"
LACAP = 1520
CELEC = Path("/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv")
PROD_JOBS = ("rri_ec", "rri_post", "mpas_post", "mpasvec", "mpas_clean", "wrfdatos", "tablero", "ensview", "veccycle",
             "wrfh_ctl", "wrfh_ops", "wrfh_qm")
MAXW, NODE_TOTAL = 4, 12
for d in (ANA, RST, FLOW, LAKE, CYC, LOG, ST):
    d.mkdir(parents=True, exist_ok=True)


def log(*a):
    msg = f"{dt.datetime.utcnow():%Y-%m-%d %H:%M:%S}Z " + " ".join(map(str, a))
    print(msg, flush=True)
    with open(LOG / "hindcast.log", "a") as fh:
        fh.write(msg + "\n")


def rst(t):
    return RST / f"RESTART.{t:%Y%m%d%H}_DOMAIN2", RST / f"HYDRO_RST.{t:%Y-%m-%d_%H}:00_DOMAIN1"


def have(t):
    return all(p.exists() for p in rst(t))


def restarts():
    out = []
    for p in RST.glob("RESTART.*_DOMAIN2"):
        t = dt.datetime.strptime(p.name[8:18], "%Y%m%d%H")
        if have(t): out.append(t)
    return sorted(out)


def _member_dir(cycle, member):
    """As ops common.member_dir, but an ens/fcsts dir without wrfout_d02 does not win over the operational ARG tree."""
    p = P.ENS / f"{cycle}-{member}"
    if p.is_dir() and any(p.glob("wrfout_d02_*")):
        return p
    drv, phys = member.split("-", 1)
    if phys == "arg":
        q = P.OPER / f"{cycle}-WRF4.7.1-{drv.upper()}-GUAYAS2-ARG"
        if q.is_dir(): return q
    return p if p.is_dir() else None


def bind():
    if hashlib.md5(RULE4.read_bytes()).hexdigest() != RULE_MD5:
        raise RuntimeError("v4cap rule md5 mismatch")
    rundir.DOMAIN, rundir.EXE, rundir.RULE, rundir.rst_paths = DOM5, EXE4, RULE4, rst
    forcing.member_dir = _member_dir


def check_v4(rd):
    ml = Path(rd, "model.log").read_text(errors="ignore")
    if "flood_v4 target k=" not in ml or "flood_v4 below-target k=" not in ml:
        raise RuntimeError("model.log lacks the flood_v4 lines")
    if Path(rd, "DOMAIN").resolve() != DOM5.resolve():
        raise RuntimeError("run dir DOMAIN is not round 5 (ops common.DOMAIN)")


def run_model(rd, timeout):
    rc, wall = P.mpirun(rd, timeout=timeout)
    if rc:
        raise RuntimeError(f"wrf_hydro rc {rc}: " + Path(rd, "model.log").read_text(errors="ignore")[-300:])
    check_v4(rd)
    for f in rd.glob("diag_hydro.*"): f.unlink()
    return wall


def prod_newest_restart():
    ts = [dt.datetime.strptime(p.name[8:18], "%Y%m%d%H") for p in P.RST.glob("RESTART.*_DOMAIN2")]
    return max(t for t in ts if P.have_rst(t))


def forcing_dir(t_end):
    fd = ANA / f"forcing_{REG}"; fd.mkdir(exist_ok=True)
    srcs = [P.W / "forcing" / REG, P.ANA / "forcing"]
    t = SEED_T + dt.timedelta(hours=1); n = 0
    while t <= t_end:
        name = f"{t:%Y%m%d%H}.LDASIN_DOMAIN1"
        if not (fd / name).exists():
            src = srcs[0] if t <= dt.datetime(2026, 11, 28) else srcs[1]
            if not (src / name).exists(): raise RuntimeError(f"no forcing {src / name}")
            os.link(src / name, fd / name)
        n += 1; t += dt.timedelta(hours=1)
    return fd, n


def save_day_npz(path, **arrs):
    tmp = str(path) + ".tmp.npz"
    np.savez_compressed(tmp, **arrs); os.chmod(tmp, 0o644); os.replace(tmp, path)


def convert(rd):
    """CHRTOUT/LAKEOUT -> daily npz (complete days only), verify, then delete the hourly netCDF of verified days."""
    days = {}
    for f in sorted(rd.glob("*.CHRTOUT_DOMAIN1")):
        t = dt.datetime.strptime(f.name[:12], "%Y%m%d%H%M")
        days.setdefault((t - dt.timedelta(hours=1)).date(), []).append((t, f))
    ok = []
    for day, lst in sorted(days.items()):
        if len(lst) != 24: continue
        lst.sort(); he = np.array([t for t, _ in lst], "datetime64[h]")
        q = np.stack([np.asarray(nc.Dataset(f)["streamflow"][:], np.float32) for _, f in lst])
        out = FLOW / f"{day:%Y%m%d}.npz"; save_day_npz(out, q=q, hours_ending=he)
        lf = [rd / f.name.replace("CHRTOUT_DOMAIN1", "LAKEOUT_DOMAIN1") for _, f in lst]
        if all(x.exists() for x in lf):
            lk = {k: [] for k in ("inflow", "outflow", "water_sfc_elev")}
            for x in lf:
                with nc.Dataset(x) as d:
                    for k in lk: lk[k].append(np.asarray(d[k][:], np.float32))
            save_day_npz(LAKE / f"{day:%Y%m%d}.npz", hours_ending=he, **{k: np.stack(v) for k, v in lk.items()})
        z = np.load(out)                                                     # verify before deleting the netCDF
        if z["q"].shape == (24, q.shape[1]) and z["q"].dtype == np.float32 and np.array_equal(z["q"], q) \
                and len(z["hours_ending"]) == 24:
            for _, f in lst: f.unlink()
            for x in lf:
                if x.exists(): x.unlink()
            ok.append(f"{day:%Y%m%d}")
        else:
            log(f"convert: {day} npz did not verify; netCDF kept")
    return ok


def link_restarts(rd, t_from, t_to):
    t, new = t_from, []
    while t <= t_to:
        for src, dst in zip((rd / rst(t)[0].name, rd / rst(t)[1].name), rst(t)):
            if not src.exists(): raise RuntimeError(f"missing restart {src}")
            if dst.exists(): dst.unlink()
            os.link(src, dst)
        new.append(f"{t:%Y%m%d%H}"); t += dt.timedelta(days=1)
    return new


def analysis():
    bind()
    t_end = prod_newest_restart()
    for src, dst in zip((SEED_DIR / f"RESTART.{SEED_T:%Y%m%d%H}_DOMAIN2", SEED_DIR / f"HYDRO_RST.{SEED_T:%Y-%m-%d_%H}:00_DOMAIN1"), rst(SEED_T)):
        if not dst.exists(): os.link(src, dst)
    fd, n = forcing_dir(t_end)
    st = P.read_json(ANA / "status.json", {})
    st.update(domain=str(DOM5), exe=str(EXE4), rule=str(RULE4),
              forcing=f"{REG} to 2026112800, then ops/analysis/forcing (ops gauge-scaled PARDIG)")
    log(f"analysis: forcing {n} h to {t_end:%Y%m%d%H}")
    if not have(T_OCT):
        rd = ANA / "runs" / f"seg1_{SEED_T:%Y%m%d%H}_{T_OCT:%Y%m%d%H}"
        if rd.exists(): shutil.rmtree(rd)
        kh = int((T_OCT - SEED_T).total_seconds() // 3600)
        rundir.build(rd, SEED_T, T_OCT, fd, SEED_T, kh, chrtout=False)
        st["seg1_s"] = run_model(rd, 4 * 3600)
        link_restarts(rd, T_OCT, T_OCT)
        for pat in ("*.LDASOUT_DOMAIN2", "*.LAKEOUT_DOMAIN1", "*.CHRTOUT_DOMAIN1"):
            for f in rd.glob(pat): f.unlink()
        log(f"analysis seg 1 ok: {st['seg1_s']} s"); P.atomic_write(ANA / "status.json", st)
    t0 = max(t for t in restarts() if t >= T_OCT) if any(t >= T_OCT for t in restarts()) else T_OCT
    if t0 < t_end:
        rd = ANA / "runs" / f"seg2_{t0:%Y%m%d%H}_{t_end:%Y%m%d%H}"
        if rd.exists(): shutil.rmtree(rd)
        rundir.build(rd, t0, t_end, fd, t0, 24, chrtout=True)
        w = run_model(rd, 3 * 3600); st.setdefault("seg2_s", []).append([f"{t0:%Y%m%d%H}", f"{t_end:%Y%m%d%H}", w])
        new = link_restarts(rd, t0 + dt.timedelta(days=1), t_end)
        days = convert(rd)
        for f in rd.glob("*.LDASOUT_DOMAIN2"): f.unlink()
        left = len(list(rd.glob("*.CHRTOUT_DOMAIN1")))
        if left == 0: [f.unlink() for f in rd.glob("*.LAKEOUT_DOMAIN1")]
        log(f"analysis seg 2 {t0:%Y%m%d%H}->{t_end:%Y%m%d%H} ok: {w}s, restarts {new[0]}..{new[-1]}, "
            f"{len(days)} flow days, {left} unconverted CHRTOUT left")
    st.update(ok=True, end=f"{t_end}", restarts=len(restarts()), flow_days=len(list(FLOW.glob('*.npz'))),
              finished=f"{dt.datetime.utcnow():%Y-%m-%dT%H:%M:%SZ}")
    P.atomic_write(ANA / "status.json", st)
    return 0


# ---------------------------------------------------------------- members
def horizon(cycle, member):
    FC = dt.datetime.strptime(cycle, "%Y%m%d%H"); d = _member_dir(cycle, member)
    if d is None: return 0
    h = 0
    while h < P.LEAD_H and (d / f"wrfout_d02_{FC + dt.timedelta(hours=h + 1):%Y-%m-%d_%H}:00:00").exists():
        h += 1
    return h if (d / f"wrfout_d02_{FC:%Y-%m-%d_%H}:00:00").exists() else 0


def cycle_members(cycle):
    ms = set()
    for p in P.ENS.glob(f"{cycle}-*"):
        if p.is_dir() and any(p.glob("wrfout_d02_*")): ms.add(p.name[len(cycle) + 1:])
    for p in P.OPER.glob(f"{cycle}-WRF4.7.1-*-GUAYAS2-ARG"):
        if any(p.glob("wrfout_d02_*")): ms.add(p.name.split("-")[2].lower() + "-arg")
    return sorted(ms)


def plan(max_age=1800):
    f = ST / "plan.json"
    if f.exists() and time.time() - f.stat().st_mtime < max_age:
        d = json.loads(f.read_text()); return d["cycles"], d["skips"]
    cyc, skips = _plan(); P.atomic_write(f, dict(cycles=cyc, skips=skips)); return cyc, skips


def _plan():
    now = dt.datetime.utcnow(); t = dt.datetime.strptime(FIRST_CYCLE, "%Y%m%d%H")
    cyc, skips = {}, []
    while t <= now - dt.timedelta(hours=6):
        c = f"{t:%Y%m%d%H}"; ms = [(m, horizon(c, m)) for m in cycle_members(c)]
        good = [m for m, h in ms if h >= 72]
        if good: cyc[c] = good
        else: skips.append(c)
        if ms and len(good) < len(ms): skips.append(f"{c}:" + ",".join(f"{m}({h}h)" for m, h in ms if h < 72))
        t += dt.timedelta(hours=12)
    return cyc, skips


def mstate(c, m):
    d = CYC / c / m
    if (d / "done.json").exists(): return "done"
    if (d / "FAILED").exists(): return "failed"
    if (d / "CLAIM").exists():
        return "claimed" if time.time() - (d / "CLAIM").stat().st_mtime < 3 * 3600 else "stale"
    return "todo"


def _read_radfill(rd, cyc, m, T, FC, src):
    """MPAS members converted before 2026-11-26 12Z carry no GLW (20 Nov: no SWDOWN either). Take the missing radiation
    field(s) for that hour from the same driver's WRF control (<drv>-arg): the forecast cycle's own file when it has
    the hour, else the ops chain choice. Everything else (rain, T2, Q2, PSFC, wind) stays the member's own.
    Counted in forcing_sources under 'radfill:<FIELDS>:<member>@<cycle>'."""
    a1, _ = rd.read(forcing.wpath(cyc, m, T))
    ctl = m.split("-")[0] + "-arg"
    ch = (FC, ctl) if (T > FC and forcing.has(FC, ctl, T)) else forcing.chain_choice(ctl, T)
    with nc.Dataset(forcing.wpath(cyc, m, T)) as d:
        miss = [v for v in forcing.MAP.values() if v not in d.variables]
        if not set(miss) <= {"SWDOWN", "GLW"}: raise RuntimeError(f"{m} {cyc:%Y%m%d%H}: fields missing {miss}")
        if ch is None: raise RuntimeError(f"{m} {cyc:%Y%m%d%H}: no {ctl} file to fill {miss} at {T}")
        with nc.Dataset(forcing.wpath(ch[0], ch[1], T)) as b:
            met = {k: np.asarray((b if v in miss else d)[v][0, forcing.R, forcing.C], np.float32)
                   for k, v in forcing.MAP.items()}
    k = f"radfill:{'+'.join(miss)}:{ch[1]}@{ch[0]:%Y%m%d%H}"; src[k] = src.get(k, 0) + 1
    return a1, met


def member_forcing(cycle, member, ts, out, qm, hmax):
    """ops forcing.member_forcing with the horizon cut at the member's own wrfout (October members ran 72 h)."""
    FC = pd.Timestamp(dt.datetime.strptime(cycle, "%Y%m%d%H")); ts = pd.Timestamp(ts)
    os.makedirs(out, exist_ok=True); rd = forcing._Reader(full=qm is not None); src = {}
    for T in pd.date_range(ts + pd.Timedelta(hours=1), FC + pd.Timedelta(hours=hmax), freq="h"):
        ch = (FC, member) if T > FC else forcing.chain_choice(member, T)
        if ch is None or (T > FC and not forcing.has(FC, member, T)):
            raise RuntimeError(f"{member} {cycle}: no wrfout/chain file for {T}")
        cyc, m = ch
        a0, _ = rd.read(forcing.wpath(cyc, m, T - pd.Timedelta(hours=1)))
        try:
            a1, met = rd.read(forcing.wpath(cyc, m, T), met=True)
        except IndexError:
            a1, met = _read_radfill(rd, cyc, m, T, FC, src)
        hr = np.maximum(a1 - a0, 0.0); lead = int((T - cyc).total_seconds() // 3600)
        if qm is not None: hr = qm(hr, lead)[forcing.R, forcing.C]
        forcing.write_ldasin(out, T, met, hr, f"{m} {cyc:%Y%m%d%H} lead {lead}" + (f" QM {qm.version}" if qm else " raw"))
        k = f"{m}@{cyc:%Y%m%d%H}"; src[k] = src.get(k, 0) + 1
    return src


def run_member(cycle, member, qm):
    FC = dt.datetime.strptime(cycle, "%Y%m%d%H"); md = CYC / cycle / member
    t0 = time.time(); info = dict(cycle=cycle, member=member, variant="round 5 + v4cap hindcast", domain=str(DOM5),
                                  exe=str(EXE4), rule=str(RULE4), qm=qm.version, qm_file=str(QMF), flags=[])
    try:
        hmax = horizon(cycle, member)
        if hmax < 72: raise RuntimeError(f"wrfout horizon {hmax} h")
        ts, how = rundir.forecast_start(cycle); info["start_rule"] = how
        tr = ts
        if not have(ts):
            ok = [t for t in restarts() if t <= ts]
            if not ok: raise RuntimeError(f"no hindcast restart at or before {ts}")
            tr = ok[-1]; info["flags"].append(f"no restart at {ts:%Y%m%d%H}; started {tr:%Y%m%d%H}")
        res = rundir.rri_reservoir_state(tr)
        if res is None: info["flags"].append("no RRI reservoir state at the start: own restart level")
        info.update(start=f"{tr:%Y-%m-%d %H}Z", reservoir=res, horizon_h=hmax)
        fd = md / "FORCING"; shutil.rmtree(fd, ignore_errors=True)
        t1 = time.time(); info["forcing_sources"] = member_forcing(cycle, member, tr, fd, qm, hmax)
        info["forcing_s"] = round(time.time() - t1, 1)
        nf = sum(v for k, v in info["forcing_sources"].items() if k.startswith("radfill:"))
        if nf: info["flags"].append(f"radiation missing in {nf} h of the member's files: filled from the driver's WRF control")
        rd = md / "run"; shutil.rmtree(rd, ignore_errors=True)
        end = FC + dt.timedelta(hours=hmax)
        rundir.build(rd, tr, end, fd, tr, int((end - tr).total_seconds() // 3600), chrtout=True, reservoir=res)
        info["model_s"] = run_model(rd, 3600)
        fs = sorted(rd.glob("*.CHRTOUT_DOMAIN1"))
        times = np.array([dt.datetime.strptime(f.name[:12], "%Y%m%d%H%M") for f in fs], "datetime64[h]")
        q = np.stack([np.asarray(nc.Dataset(f)["streamflow"][:], np.float32) for f in fs])
        save_day_npz(md / "flow.npz", q=q, times=times)
        ls = sorted(rd.glob("*.LAKEOUT_DOMAIN1")); lk = {k: [] for k in ("inflow", "outflow", "water_sfc_elev")}
        for f in ls:
            with nc.Dataset(f) as d:
                for k in lk: lk[k].append(np.asarray(d[k][:], np.float32))
        save_day_npz(md / "lake.npz", times=np.array([dt.datetime.strptime(f.name[:12], "%Y%m%d%H%M") for f in ls],
                                                      "datetime64[h]"), **{k: np.stack(v) for k, v in lk.items()})
        if np.load(md / "flow.npz")["q"].shape != q.shape: raise RuntimeError("flow.npz did not verify")
        shutil.rmtree(rd, ignore_errors=True); shutil.rmtree(fd, ignore_errors=True)
        info["total_s"] = round(time.time() - t0, 1); info["finished"] = f"{dt.datetime.utcnow():%Y-%m-%dT%H:%M:%SZ}"
        P.atomic_write(md / "done.json", info)
        log(f"member {cycle} {member} ok: start {info['start']} ({how}) {hmax} h, forcing {info['forcing_s']}s "
            f"model {info['model_s']}s" + (f" flags {info['flags']}" if info["flags"] else ""))
    except Exception as e:
        P.atomic_write(md / "FAILED", f"{dt.datetime.utcnow():%Y-%m-%dT%H:%MZ} {e!r}\n{traceback.format_exc()[-1500:]}")
        log(f"member {cycle} {member} FAILED: {e!r}"[:500])
    finally:
        c = md / "CLAIM"
        if c.exists(): c.unlink()


def claim(c, m):
    d = CYC / c / m; d.mkdir(parents=True, exist_ok=True)
    if mstate(c, m) == "stale": (d / "CLAIM").unlink()
    try:
        fd = os.open(d / "CLAIM", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        os.write(fd, os.environ.get("SLURM_JOB_ID", "x").encode()); os.close(fd); return True
    except FileExistsError:
        return False


def todo():
    if not (ANA / "status.json").exists() or not P.read_json(ANA / "status.json", {}).get("ok"): return []
    cyc, _ = plan()
    last = restarts()[-1]
    return [(c, m) for c, ms in cyc.items() for m in ms
            if mstate(c, m) in ("todo", "stale") and dt.datetime.strptime(c, "%Y%m%d%H").replace(hour=0) <= last]


def stopped():
    return (HC / "STOP").exists()


def work():
    bind(); qm = RN.QMPooled(QMF, key="POOLED"); n = 0
    while not stopped():
        nxt = None
        for c, m in todo():
            if claim(c, m): nxt = (c, m); break
        if nxt is None: break
        run_member(*nxt, qm); n += 1
    log(f"worker {os.environ.get('SLURM_JOB_ID')}: {n} members, {'STOP' if stopped() else 'nothing left'}")
    return 0


# ---------------------------------------------------------------- controller pieces
def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


def gate():
    W = lambda r: any(k in r for k in ("Dependency", "BeginTime", "JobHeld"))
    pend = [l.split()[0] for l in sh("squeue -u snesbitt -h -p node -t PD -o '%j %R'").splitlines()
            if l.strip() and (l.split()[0] in PROD_JOBS or l.split()[0].endswith("_pre_ec2")) and not W(l)]
    if pend: return False, f"production pending: {sorted(set(pend))}"
    jobs = [l.split("|") for l in sh("squeue -u snesbitt -h -p node -o '%j|%T|%R'").splitlines() if l.strip()]
    total = sum(1 for j, s, r in jobs if s == "RUNNING" or (s == "PENDING" and not W(r)))
    nw = sum(1 for j, s, r in jobs if j == "wrfh_r5hcw")
    if nw >= MAXW: return False, f"{nw} hindcast workers"
    if total + 1 > NODE_TOTAL: return False, f"{total} snesbitt jobs on node"
    return True, f"ok ({nw} workers, {total} node jobs)"


def scan():
    st = P.read_json(ANA / "status.json", {})
    if not st.get("ok"): return False, "analysis not done"
    t = todo()
    unclaimed = len(t)
    return (unclaimed > 0), f"{unclaimed} members unclaimed"


def sanity():
    """La Capilla daily-mean flow: hindcast analysis vs the production analysis archive (ops/analysis/flow)."""
    rows = []
    for f in sorted(FLOW.glob("*.npz")):
        day = f.name[:8]; g = P.ANA / "flow" / f.name
        h = float(np.load(f)["q"][:, LACAP].mean())
        p = float(np.load(g)["q"][:, LACAP].mean()) if g.exists() else np.nan
        g5 = C5 / "analysis/flow" / f.name
        c5 = float(np.load(g5)["q"][:, LACAP].mean()) if g5.exists() else np.nan
        rows.append(dict(day=day, hindcast=round(h, 1), production=round(p, 1), calib5=round(c5, 1)))
    df = pd.DataFrame(rows); df.to_csv(HC / "sanity_lacapilla.csv", index=False)
    w = df[(df.day >= "20261014") & (df.day <= "20261202")].dropna()
    if len(w):
        print(f"14 Oct-2 Dec ({len(w)} days): hindcast mean {w.hindcast.mean():.1f}, production {w.production.mean():.1f} m3/s, "
              f"ratio {w.hindcast.mean() / w.production.mean():.2f}, r {np.corrcoef(w.hindcast, w.production)[0, 1]:.2f}, "
              f"max {w.hindcast.max():.0f} vs {w.production.max():.0f}")
        print(f"vs calib5 hindcast: round5 mean {w.hindcast.mean():.1f}, calib5 {w.calib5.mean():.1f}, ratio "
              f"{w.hindcast.mean() / w.calib5.mean():.2f}, r {np.corrcoef(w.hindcast, w.calib5)[0, 1]:.2f}")
    try:                                                           # CELEC La Capilla, Ecuador local days, read in place
        c = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date")["Q_lacapilla"]
        def local(root):
            fs = sorted(root.glob("2026*.npz")); q = np.concatenate([np.load(f)["q"][:, LACAP] for f in fs])
            t = pd.to_datetime(np.concatenate([np.load(f)["hours_ending"] for f in fs])) - pd.Timedelta(hours=5)
            s = pd.Series(q, index=t)
            g = s.groupby(s.index.normalize()); return g.mean()[g.size() == 24]
        h, p, k5 = local(FLOW), local(P.ANA / "flow"), local(C5 / "analysis/flow")
        j = pd.concat(dict(hindcast=h, production=p, calib5=k5, obs=c), axis=1)
        j = j[(j.index >= "2026-10-14") & (j.index <= "2026-12-02")].dropna()
        if len(j):
            print(f"vs CELEC, {len(j)} local days {j.index[0]:%d %b}-{j.index[-1]:%d %b}: mean obs {j.obs.mean():.1f}, "
                  f"hindcast {j.hindcast.mean():.1f} (r {j.hindcast.corr(j.obs):.2f}), production {j.production.mean():.1f} "
                  f"(r {j.production.corr(j.obs):.2f}), calib5 {j.calib5.mean():.1f} (r {j.calib5.corr(j.obs):.2f}) m3/s; "
                  f"bias round5 {j.hindcast.mean() / j.obs.mean():.2f}x, calib5 {j.calib5.mean() / j.obs.mean():.2f}x")
        else:
            print("CELEC: no overlapping days")
    except Exception as e:
        print(f"CELEC comparison skipped: {e!r}")
    return 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=("analysis", "scan", "gate", "work", "plan", "sanity"))
    a = ap.parse_args()
    if a.cmd == "analysis": return analysis()
    if a.cmd == "work": return work()
    if a.cmd == "sanity": return sanity()
    if a.cmd == "plan":
        cyc, skips = plan(0); print(len(cyc), "cycles,", sum(map(len, cyc.values())), "members"); print("skips:", skips)
        for c, ms in cyc.items(): print(c, ms)
        return 0
    ok, why = scan() if a.cmd == "scan" else gate()
    print(why); return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
