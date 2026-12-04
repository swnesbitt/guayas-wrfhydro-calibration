"""Continuous WRF-Hydro river reanalysis 2016 -> now, round 5 + v4cap (research; nothing published).

Steve 2026-12-04: "Just do the hindcast on rivers" -> river percentiles / return periods for the Tablero.
Configuration identical to hindcast_r5v4cap (job 1257528) and to production since the 2026-12-04 11:25Z switch:
domain calib4/domains/full_pd_c4r5 (ops common.DOMAIN), build v5.4.0-spatial-rri4, ops/rule/reservoir_rule_v4cap.txt,
ops templates via ops/rundir.build; Daule-Peripa level carried by the restarts (init_level -1), cold start from the rule
file's init_level.

Forcing (hardlinked into forcing/, every hour checked, no gap / duplicate at the boundaries):
  2016-01-01 09Z .. 2017-05-31 23Z  forcing/pardigreg22_1617   regional gauge-scaled PARDIG (logistic factor)
  2017-06-01 00Z .. 2025-11-23 00Z  forcing/pardigreg22_1725
  2025-11-23 01Z .. 2026-11-28 00Z  forcing/pardigreg22_2026
  2026-11-28 01Z ..                 ops/analysis/forcing      OPS gauge-scaled PARDIG (not pardigreg)
Segments (state/<seg>.done; one segment per job, the job resubmits itself; STOP ends the chain):
  p0     2016-01-01 08Z -> 2017-01-01 08Z  cold start, CHRTOUT off (spin-up pass 1)
  p1     2016-01-01 08Z -> 2017-01-01 00Z  from p0's end state relabeled to 2016-01-01 08Z ("2016 twice")
  yYYYY  YYYY-01-01 -> YYYY+1-01-01        2017..2025, restart at each 1 Jan
  y2026  2026-01-01 -> newest production analysis day, daily 00Z restarts (only the last 60 days kept)
  extend later: newest restart -> newest production analysis day (python reanalysis.py extend)
Output: flow/<YYYYMMDD>.npz  q [24, 3128] float32 + hours_ending (ops format), lake/<YYYYMMDD>.npz Daule-Peripa inflow,
outflow, water_sfc_elev hourly; CHRTOUT/LAKEOUT deleted only after the day's npz verified.
"""
import sys
import argparse, datetime as dt, json, os, re, shutil, subprocess, time, traceback, hashlib
from pathlib import Path
import numpy as np, netCDF4 as nc

OPS = Path("/data/elnino-ec/a/snesbitt/wrfhydro/ops")
sys.path.insert(0, str(OPS))
import common as P                           # noqa: E402  (production, read-only)
import rundir                                # noqa: E402

RA = Path("/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap")
DOM = P.W / "calib4/domains/full_pd_c4r5"
EXE4 = P.W / "build/v5.4.0-spatial-rri4/Run/wrf_hydro_NoahMP.exe"
RULE4 = OPS / "rule/reservoir_rule_v4cap.txt"
RULE_MD5 = "a16bbddf3a48a4cc9d9294599fb5447c"
FORC, RST, FLOW, LAKE, RUNS, ST, LOG = (RA / x for x in ("forcing", "restarts", "flow", "lake", "runs", "state", "logs"))
SRC = [(dt.datetime(2017, 5, 31, 23), P.W / "forcing/pardigreg22_1617"),
       (dt.datetime(2025, 11, 23, 0), P.W / "forcing/pardigreg22_1725"),
       (dt.datetime(2026, 11, 28, 0), P.W / "forcing/pardigreg22_2026"),
       (dt.datetime(2100, 1, 1), P.ANA / "forcing")]
T0 = dt.datetime(2016, 1, 1, 8)
KEEP_DAILY_D = 60
for d in (FORC, RST, FLOW, LAKE, RUNS, ST, LOG):
    d.mkdir(parents=True, exist_ok=True)


def log(*a):
    msg = f"{dt.datetime.utcnow():%Y-%m-%d %H:%M:%S}Z " + " ".join(map(str, a))
    print(msg, flush=True)
    with open(LOG / "reanalysis.log", "a") as fh:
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


def bind():
    if hashlib.md5(RULE4.read_bytes()).hexdigest() != RULE_MD5: raise RuntimeError("v4cap rule md5 mismatch")
    if DOM.resolve() != P.DOMAIN.resolve(): raise RuntimeError("round-5 domain is no longer ops common.DOMAIN")
    rundir.DOMAIN, rundir.EXE, rundir.RULE, rundir.rst_paths = DOM, EXE4, RULE4, rst


def prod_newest_restart():
    ts = [dt.datetime.strptime(p.name[8:18], "%Y%m%d%H") for p in P.RST.glob("RESTART.*_DOMAIN2")]
    return max(t for t in ts if P.have_rst(t))


def forcing(t_end):
    """Hardlink every hour ending (T0, t_end] from its one source; fail on a gap or a duplicate at a boundary."""
    t, n, made = T0 + dt.timedelta(hours=1), 0, 0
    lo = T0
    for hi, src in SRC:                                              # duplicate check: no source file outside its span
        names = sorted(p.name[:10] for p in src.glob("*.LDASIN_DOMAIN1"))
        if src != P.ANA / "forcing":
            first, last = names[0], names[-1]
            log(f"forcing source {src.name}: {len(names)} files {first}..{last}, used ({lo:%Y%m%d%H}, {hi:%Y%m%d%H}]")
        lo = hi
    while t <= t_end:
        name = f"{t:%Y%m%d%H}.LDASIN_DOMAIN1"
        src = next(s for hi, s in SRC if t <= hi)
        if not (FORC / name).exists():
            if not (src / name).exists(): raise RuntimeError(f"forcing gap: {src / name}")
            os.link(src / name, FORC / name); made += 1
        n += 1; t += dt.timedelta(hours=1)
    extra = [p.name for p in FORC.glob("*.LDASIN_DOMAIN1") if not (T0 < dt.datetime.strptime(p.name[:10], "%Y%m%d%H") <= t_end)]
    if extra: raise RuntimeError(f"forcing dir has {len(extra)} files outside the span, e.g. {extra[:3]}")
    return n, made


def segments(t_end):
    s = [("p0", T0, dt.datetime(2017, 1, 1, 8), "cold", False, None),
         ("p1", T0, dt.datetime(2017, 1, 1), "relabel", True, None)]
    for y in range(2017, 2026):
        s.append((f"y{y}", dt.datetime(y, 1, 1), dt.datetime(y + 1, 1, 1), "restart", True, None))
    s.append(("y2026", dt.datetime(2026, 1, 1), t_end, "restart", True, 24))
    return s


def run_model(rd, timeout):
    rc, wall = P.mpirun(rd, timeout=timeout)
    ml = Path(rd, "model.log").read_text(errors="ignore")
    if rc: raise RuntimeError(f"wrf_hydro rc {rc}: " + ml[-300:])
    if "flood_v4 target k=" not in ml or "flood_v4 below-target k=" not in ml:
        raise RuntimeError("model.log lacks the flood_v4 lines")
    if Path(rd, "DOMAIN").resolve() != DOM.resolve(): raise RuntimeError("run dir DOMAIN is not round 5")
    for f in rd.glob("diag_hydro.*"): f.unlink()
    return wall


def save(path, **a):
    tmp = str(path) + ".tmp.npz"; np.savez_compressed(tmp, **a); os.chmod(tmp, 0o644); os.replace(tmp, path)


def convert(rd):
    days = {}
    for f in sorted(rd.glob("*.CHRTOUT_DOMAIN1")):
        t = dt.datetime.strptime(f.name[:12], "%Y%m%d%H%M")
        days.setdefault((t - dt.timedelta(hours=1)).date(), []).append((t, f))
    ok, partial = 0, []
    for day, lst in sorted(days.items()):
        lst.sort(); lf = [rd / f.name.replace("CHRTOUT_DOMAIN1", "LAKEOUT_DOMAIN1") for _, f in lst]
        if len(lst) != 24:
            partial.append(f"{day:%Y%m%d}({len(lst)}h)")
            for _, f in lst: f.unlink()
            continue
        he = np.array([t for t, _ in lst], "datetime64[h]")
        q = np.stack([np.asarray(nc.Dataset(f)["streamflow"][:], np.float32) for _, f in lst])
        out = FLOW / f"{day:%Y%m%d}.npz"; save(out, q=q, hours_ending=he)
        lk = {k: [] for k in ("inflow", "outflow", "water_sfc_elev")}
        for x in lf:
            with nc.Dataset(x) as d:
                for k in lk: lk[k].append(np.asarray(d[k][:], np.float32))
        save(LAKE / f"{day:%Y%m%d}.npz", hours_ending=he, **{k: np.stack(v) for k, v in lk.items()})
        z = np.load(out)
        if z["q"].shape == q.shape == (24, q.shape[1]) and z["q"].dtype == np.float32 and np.array_equal(z["q"], q):
            for _, f in lst: f.unlink()
            for x in lf: x.unlink()
            ok += 1
        else:
            raise RuntimeError(f"{day} npz did not verify; netCDF kept")
    for x in rd.glob("*.LAKEOUT_DOMAIN1"): x.unlink()                 # LAKEOUT at hours with no CHRTOUT (t0)
    return ok, partial


def link_restarts(rd, times):
    for t in times:
        for src, dst in zip((rd / rst(t)[0].name, rd / rst(t)[1].name), rst(t)):
            if not src.exists(): raise RuntimeError(f"missing restart {src}")
            if dst.exists(): dst.unlink()
            os.link(src, dst)


def relabel(t_from, t_to):
    """Copy the restart at t_from to restart files labeled t_to (2016 spun up twice)."""
    for src, dst in zip(rst(t_from), rst(t_to)):
        shutil.copy(src, dst)
    with nc.Dataset(rst(t_to)[0], "a") as d:
        if "Times" in d.variables:
            s = f"{t_to:%Y-%m-%d_%H}:00:00"; d["Times"][0, :len(s)] = nc.stringtochar(np.array([s], f"S{len(s)}"))[0]
    with nc.Dataset(rst(t_to)[1], "a") as d:
        d.setncattr("Restart_Time", f"{t_to:%Y-%m-%d_%H}:00:00")     # Since_Date left as is


def cold(rd):
    for f, key in (("namelist.hrldas", "RESTART_FILENAME_REQUESTED"), ("hydro.namelist", "RESTART_FILE")):
        p = rd / f; s = p.read_text()
        s2 = re.sub(rf"^(\s*){key}(\s*=)", rf"\1! {key}\2", s, flags=re.M)
        if s2 == s: raise RuntimeError(f"{key} not found in {f}")
        p.write_text(s2)
    init = re.search(r"^init_level .*$", RULE4.read_text(), flags=re.M).group(0)
    p = rd / "reservoir_rule.txt"; p.write_text(re.sub(r"^init_level .*$", init, p.read_text(), flags=re.M))


def run_segment(name, t0, t1, how, chrtout, every):
    rd = RUNS / name
    if rd.exists(): shutil.rmtree(rd)
    kh = int((t1 - t0).total_seconds() // 3600)
    if how == "relabel":
        relabel(dt.datetime(2017, 1, 1, 8), t0)
    rundir.build(rd, t0, t1, FORC, t0, every or kh, chrtout=chrtout)
    if how == "cold": cold(rd)
    wall = run_model(rd, 4 * 3600)
    times = [t1] if not every else [t0 + dt.timedelta(hours=every * k) for k in range(1, kh // every + 1)]
    link_restarts(rd, times)
    nd, partial = convert(rd) if chrtout else (0, [])
    for pat in ("*.LDASOUT_DOMAIN2", "*.LAKEOUT_DOMAIN1", "*.CHRTOUT_DOMAIN1", "*.CHANOBS_DOMAIN1", "RESTART.*", "HYDRO_RST.*"):
        for f in rd.glob(pat): f.unlink()
    prune()
    ml = Path(rd, "model.log").read_text(errors="ignore")
    rl = sorted({l.strip() for l in ml.splitlines() if "flood_v4" in l})
    info = dict(segment=name, start=f"{t0}", end=f"{t1}", how=how, model_s=wall, flow_days=nd, partial_days=partial,
                restarts=[f"{t:%Y%m%d%H}" for t in times][-3:], rule_lines=rl, finished=f"{dt.datetime.utcnow():%Y-%m-%dT%H:%M:%SZ}")
    P.atomic_write(ST / f"{name}.done", info)
    log(f"segment {name} {t0:%Y%m%d%H}->{t1:%Y%m%d%H} ok: model {wall}s, {nd} flow days, partial {partial}")


def prune():
    """Keep every 1 Jan 00Z restart (+ the 2016 spin-up pair) and the daily ones of the last 60 days."""
    ts = restarts()
    if not ts: return
    cut = ts[-1] - dt.timedelta(days=KEEP_DAILY_D)
    for t in ts:
        if t < cut and not (t.month == 1 and t.day == 1 and t.hour == 0) and t not in (T0, dt.datetime(2017, 1, 1, 8)):
            for p in rst(t): p.unlink()


def step():
    bind()
    t_end = prod_newest_restart()
    n, made = forcing(t_end)
    for seg in segments(t_end):
        if (ST / f"{seg[0]}.done").exists(): continue
        if seg[0] == "y2026": seg = seg[:2] + (t_end,) + seg[3:]
        log(f"forcing {n} h to {t_end:%Y%m%d%H} ({made} new links); running {seg[0]}")
        run_segment(*seg)
        return 0 if any(not (ST / f"{s[0]}.done").exists() for s in segments(t_end)) else 10
    return 10


def extend():
    bind()
    t_end = prod_newest_restart(); t0 = restarts()[-1]
    if t_end <= t0: return 0
    forcing(t_end)
    run_segment(f"ext_{t0:%Y%m%d%H}_{t_end:%Y%m%d%H}", t0, t_end, "restart", True, 24)
    return 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=("step", "extend", "forcing", "status"))
    a = ap.parse_args()
    if a.cmd == "step":
        try:
            return step()
        except Exception as e:
            log(f"step FAILED: {e!r}"[:600]); traceback.print_exc(); return 1
    if a.cmd == "extend": return extend()
    if a.cmd == "forcing":
        print(forcing(prod_newest_restart())); return 0
    if a.cmd == "status":
        for s in segments(prod_newest_restart()):
            f = ST / f"{s[0]}.done"; d = P.read_json(f, {}) if f.exists() else {}
            print(s[0], "done" if d else "todo", d.get("model_s", ""), d.get("finished", ""))
        print(len(list(FLOW.glob("*.npz"))), "flow days;", len(restarts()), "restarts")
        return 0


if __name__ == "__main__":
    sys.exit(main())
