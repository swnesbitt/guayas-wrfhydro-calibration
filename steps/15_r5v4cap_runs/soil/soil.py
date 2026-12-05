"""Soil-moisture rerun of the round-5 + v4cap WRF-Hydro river reanalysis (research; nothing published).

Steve 2026-12-04: "rerun the climatology for soil moisture, to permit computing the anomaly from the daily mean".
The river reanalysis (../reanalysis_r5v4cap) wrote LDASOUT only once per segment and deleted it, so it has no soil
moisture.  This reruns the same segments from the same restarts, read in place (never written), with LDASOUT every 3 h,
and reduces SOIL_M to daily means while the model runs.

Identical to the river reanalysis: domain, executable, v4cap rule, ops templates via ops/rundir.build, start/end times,
restart files, restart frequency (y2026 writes daily restarts as the original did; they are deleted here).
Differences (output only): OUTPUT_TIMESTEP 10800 (was the segment length), CHRTOUT_DOMAIN 0 (was 1; frxst_pts_out.txt
is still written and checked against the river reanalysis' flow npz at all 7 gauge points, La Capilla = row 1520).

Segments (one per Slurm job, several in parallel; the 2016 spin-up pass p0 is not rerun, s2016 starts from p0's
relabeled end state exactly as p1 did):
  s2016  2016-01-01 08Z -> 2017-01-01 00Z  restart RESTART.2016010108 (= p1)
  yYYYY  YYYY-01-01 00Z -> YYYY+1-01-01 00Z, 2017..2025
  y2026  2026-01-01 00Z -> 2026-12-04 00Z, daily restarts (as the original y2026)

Daily mean = mean of the 8 three-hourly instantaneous states whose hour-ending day is D, i.e. D 03Z .. D+1 00Z (same
"hours ending" convention as flow/<day>.npz).  s2016 starts at 08Z so its instants are 02,05,..,23Z (spin-up year,
not in the climatology).  Days with fewer than 8 instants (segment edges) are dropped.

Usage:  python soil.py run <seg> [--test HOURS] [--chrtout] [--out-s 10800] [--tag NAME]
        python soil.py launch [--wait S]       (submit undone segments within the capacity rules; flock)
        python soil.py status
"""
import argparse, datetime as dt, fcntl, hashlib, json, os, re, shutil, subprocess, sys, time, traceback
from pathlib import Path
import numpy as np, netCDF4 as nc

OPS = Path("/data/elnino-ec/a/snesbitt/wrfhydro/ops")
sys.path.insert(0, str(OPS))
import common as P                           # noqa: E402  (production, read-only)
import rundir                                # noqa: E402  (production, read-only)

RA = Path("/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap")          # read only
SO = Path("/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap_soil")
DOM = P.W / "calib4/domains/full_pd_c4r5"
EXE4 = P.W / "build/v5.4.0-spatial-rri4/Run/wrf_hydro_NoahMP.exe"
RULE4 = OPS / "rule/reservoir_rule_v4cap.txt"
RULE_MD5 = "a16bbddf3a48a4cc9d9294599fb5447c"
RA_FORC, RA_RST, RA_FLOW, RA_ST = RA / "forcing", RA / "restarts", RA / "flow", RA / "state"
DAILY, RUNS, ST, LOG = SO / "daily", SO / "runs", SO / "state", SO / "logs"
OUT_S = 10800
THICK = np.array([0.10, 0.30, 0.60, 1.00])           # namelist soil_thick_input (m)
RZ_W = np.array([0.10, 0.30, 0.60, 0.0])             # 0-100 cm = layers 1-3 exactly
SCALE = 1e-4                                          # int16 = round(value / SCALE); -32768 = missing (water / no soil)
MISS = np.int16(-32768)
GAUGES = {2063: 2970, 2092: 2716, 2318: 2142, 2328: 1520, 2330: 1681, 2432: 1586, 3110: 3113}  # frxst id -> flow row
LACAP = 1520
MAXCONC, MAXTOTAL = 4, 9                              # soil jobs at once; snesbitt node jobs incl. the new one
PROD = re.compile(r"^(rri_ec|mpas_post|mpasvec|wrfdatos|tablero|veccycle|.*_pre_ec2|ensview|wrfh_(?!r5|soil).*|wrfh)$")
for d in (DAILY, RUNS, ST, LOG):
    d.mkdir(parents=True, exist_ok=True)


def log(*a):
    msg = f"{dt.datetime.utcnow():%Y-%m-%d %H:%M:%S}Z " + " ".join(map(str, a))
    print(msg, flush=True)
    with open(LOG / "soil.log", "a") as fh:
        fh.write(msg + "\n")


def rst(t):
    return RA_RST / f"RESTART.{t:%Y%m%d%H}_DOMAIN2", RA_RST / f"HYDRO_RST.{t:%Y-%m-%d_%H}:00_DOMAIN1"


def segments():
    s = {"s2016": (dt.datetime(2016, 1, 1, 8), dt.datetime(2017, 1, 1), None, "p1")}
    for y in range(2017, 2026):
        s[f"y{y}"] = (dt.datetime(y, 1, 1), dt.datetime(y + 1, 1, 1), None, f"y{y}")
    s["y2026"] = (dt.datetime(2026, 1, 1), dt.datetime(2026, 12, 4), 24, "y2026")
    return s


def bind():
    if hashlib.md5(RULE4.read_bytes()).hexdigest() != RULE_MD5: raise RuntimeError("v4cap rule md5 mismatch")
    rundir.DOMAIN, rundir.EXE, rundir.RULE, rundir.rst_paths = DOM, EXE4, RULE4, rst


def check_restart(t):
    """The restart at t must be the one the river chain produced: written (mtime) while the producing segment ran,
    i.e. between its .done 'finished' minus model_s minus 30 min and 'finished' (s2016's 2016010108 pair = p0's
    relabeled end state, written by p1 just before its model run)."""
    prod = {dt.datetime(2016, 1, 1, 8): ("p1", "start")}
    for y in range(2017, 2027):
        prod[dt.datetime(y, 1, 1)] = ("p1" if y == 2017 else f"y{y - 1}", "end")
    seg, how = prod.get(t, ("y2026", "end"))
    info = json.loads((RA_ST / f"{seg}.done").read_text())
    fin = dt.datetime.strptime(info["finished"], "%Y-%m-%dT%H:%M:%SZ")
    out = {}
    for p in rst(t):
        if not p.exists(): raise RuntimeError(f"missing restart {p}")
        m = dt.datetime.utcfromtimestamp(p.stat().st_mtime)
        ok = fin - dt.timedelta(seconds=info["model_s"] + 1800) <= m <= fin   # written while that segment ran
        if not ok: raise RuntimeError(f"{p.name} mtime {m} not from {seg} (finished {fin})")
        out[p.name] = f"{m:%Y-%m-%dT%H:%M:%SZ}"
    with nc.Dataset(rst(t)[1]) as d:
        rt = d.getncattr("Restart_Time")
    if not rt.startswith(f"{t:%Y-%m-%d_%H}"): raise RuntimeError(f"HYDRO_RST Restart_Time {rt} != {t}")
    return dict(producer=seg, files=out)


# ---------------------------------------------------------------------------------------------------- reduction
_static = {}


def static():
    if not _static:
        with nc.Dataset(DOM / "soil_properties.nc") as d:
            smcmax = np.asarray(d["smcmax"][0], np.float64)          # (4, y, x)
        with nc.Dataset(DOM / "wrfinput.nc") as d:
            xland = np.asarray(d["XLAND"][0]); lat = np.asarray(d["XLAT"][0]); lon = np.asarray(d["XLONG"][0])
            ivgtyp = np.asarray(d["IVGTYP"][0]).astype(int)
        # Noah-MP (module_sf_noahmpdrv.F TRANSFER_MP_PARAMETERS) hardcodes SMCMAX = 0.45 at urban cells when
        # IMPERV_OPTION = 9 (our namelist); urban = ISURBAN = 13 (MODIFIED_IGBP_MODIS_NOAH).  Without this, 62 urban
        # cells show saturation up to 1.17.
        smcmax[:, ivgtyp == 13] = 0.45
        rzmax = np.tensordot(RZ_W, smcmax, 1) / RZ_W.sum()
        _static.update(smcmax=smcmax, rzmax=rzmax, xland=xland, lat=lat, lon=lon)
    return _static


def q16(a):
    a = np.asarray(a, np.float64)
    o = np.round(a / SCALE)
    o = np.where(np.isfinite(o), np.clip(o, -32767, 32767), MISS)
    return o.astype(np.int16)


def read_soil(f):
    with nc.Dataset(f) as d:
        v = d["SOIL_M"]; v.set_auto_mask(False)
        a = np.asarray(v[0], np.float64)                             # (y, 4, x)
    a = np.where((a < -1) | (a > 1.5), np.nan, a)                    # -9999 fill at water / no-soil cells
    return np.transpose(a, (1, 0, 2))                                # (4, y, x)


def reduce_day(day, files, outdir):
    s = static()
    arr = np.stack([read_soil(f) for f in files])                    # (8, 4, y, x)
    m = arr.mean(0)
    top = m[0]
    rz = np.tensordot(RZ_W, m, 1) / RZ_W.sum()
    out = dict(date=np.array(str(day)), instants=np.array([f.name[:10] for f in files]),
               soil_m=q16(m), top10=q16(top), rootzone=q16(rz),
               sat_top10=q16(top / s["smcmax"][0]), sat_rootzone=q16(rz / s["rzmax"]),
               top10_min=q16(arr[:, 0].min(0)), top10_max=q16(arr[:, 0].max(0)))
    p = outdir / f"{day:%Y%m%d}.npz"
    tmp = str(p) + ".tmp.npz"; np.savez(tmp, **out); os.replace(tmp, p)
    with np.load(p) as z:                             # closed: open handles leave .nfs files that block rmtree
        if not np.array_equal(z["soil_m"], out["soil_m"]): raise RuntimeError(f"{p} did not verify")
    return float(np.nanmin(m)), float(np.nanmax(m))


def ldas_files(rd):
    out = {}
    for f in rd.glob("*.LDASOUT_DOMAIN2"):
        t = dt.datetime.strptime(f.name[:12], "%Y%m%d%H%M")
        out.setdefault((t - dt.timedelta(hours=1)).date(), []).append((t, f))
    return out


def reduce_pass(rd, outdir, final, out_s, stats):
    """Reduce every complete day; a day is complete once a later instant exists (its last file is closed) or the model
    has finished.  Incomplete edge days are dropped at the end.  Raw LDASOUT deleted right after its day verified."""
    per = 24 * 3600 // out_s
    days = ldas_files(rd)
    if not days: return
    newest = max(t for v in days.values() for t, _ in v)
    for day, lst in sorted(days.items()):
        lst.sort()
        last = lst[-1][0]
        closed = final or newest > last
        if day in stats.setdefault("done_days", set()):
            continue
        if len(lst) == per and closed:
            stats["done_days"].add(day)
            lo, hi = reduce_day(day, [f for _, f in lst], outdir)
            stats["days"] += 1; stats["min"] = min(stats["min"], lo); stats["max"] = max(stats["max"], hi)
            if not stats.get("keep_raw"):
                for _, f in lst: f.unlink()
        elif final or (closed and last.hour % 24 == 0 and len(lst) < per):
            stats["dropped"].append(f"{day:%Y%m%d}({len(lst)})"); stats["done_days"].add(day)
            if not stats.get("keep_raw"):
                for _, f in lst: f.unlink()
    # other output that piles up while running: LAKEOUT (hourly), restarts other than the newest (y2026 daily)
    for f in rd.glob("*.LAKEOUT_DOMAIN1"):
        if final or time.time() - f.stat().st_mtime > 300: f.unlink()
    for pat in ("RESTART.*_DOMAIN2", "HYDRO_RST.*_DOMAIN1"):
        fs = sorted(rd.glob(pat), key=lambda p: p.stat().st_mtime)
        for f in (fs if final else fs[:-1]):
            if final or time.time() - f.stat().st_mtime > 300: f.unlink()


def run_model(rd, timeout, reducer):
    cmd = ("source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh >/dev/null 2>&1; "
           "ec2_load_modules >/dev/null 2>&1; ec2_scrub_slurm_mem; ulimit -s unlimited; "
           f"export OMP_NUM_THREADS=1; mpirun -np {P.NRANKS} ./wrf_hydro.exe > model.log 2>&1")  # = ops common.mpirun
    t0 = time.time()
    pr = subprocess.Popen(["bash", "-c", cmd], cwd=rd)
    while pr.poll() is None:
        if time.time() - t0 > timeout:
            pr.kill(); raise RuntimeError("model timeout")
        time.sleep(20)
        reducer(False)
    wall = round(time.time() - t0, 1)
    ml = Path(rd, "model.log").read_text(errors="ignore")
    if pr.returncode or "finished successfully" not in ml[-4000:]:
        raise RuntimeError(f"wrf_hydro rc {pr.returncode}: " + ml[-300:])
    if "flood_v4 target k=" not in ml or "flood_v4 below-target k=" not in ml:
        raise RuntimeError("model.log lacks the flood_v4 lines")
    if Path(rd, "DOMAIN").resolve() != DOM.resolve(): raise RuntimeError("run dir DOMAIN is not round 5")
    return wall


def frxst_check(rd, t0, t1):
    """frxst_pts_out.txt (3-decimal print) vs the river reanalysis flow npz at the 7 gauges, every hour."""
    rows = {}
    for line in Path(rd, "frxst_pts_out.txt").read_text().splitlines():
        p = [x.strip() for x in line.split(",")]
        t = dt.datetime.strptime(p[1], "%Y-%m-%d %H:%M:%S")
        rows[(t, int(p[2]))] = float(p[5])
    worst, worst_lc, n, nmiss = 0.0, 0.0, 0, 0
    cache = {}
    for (t, fid), q in rows.items():
        day = (t - dt.timedelta(hours=1)).date()
        if day not in cache:
            f = RA_FLOW / f"{day:%Y%m%d}.npz"
            cache[day] = None
            if f.exists():
                with np.load(f) as z:
                    cache[day] = (z["hours_ending"], z["q"])
        if cache[day] is None: nmiss += 1; continue
        he, qq = cache[day]
        i = np.where(he == np.datetime64(t, "h"))[0]
        if not len(i): nmiss += 1; continue
        ref = float(qq[i[0], GAUGES[fid]])
        e = abs(q - ref) - 0.0005                         # print rounding
        worst = max(worst, e); n += 1
        if fid == 2328: worst_lc = max(worst_lc, e)
    return dict(points=n, not_in_reanalysis=nmiss, max_abs_err_beyond_print=round(max(worst, 0), 6),
                lacapilla_max_abs_err_beyond_print=round(max(worst_lc, 0), 6), ok=bool(n and worst <= 1e-3))


def chrtout_check(rd):
    """Test only (CHRTOUT on): every reach, every hour vs flow npz."""
    out = []
    days = {}
    for f in sorted(rd.glob("*.CHRTOUT_DOMAIN1")):
        t = dt.datetime.strptime(f.name[:12], "%Y%m%d%H%M")
        days.setdefault((t - dt.timedelta(hours=1)).date(), []).append((t, f))
    for day, lst in sorted(days.items()):
        z = np.load(RA_FLOW / f"{day:%Y%m%d}.npz")
        for t, f in sorted(lst):
            q = np.asarray(nc.Dataset(f)["streamflow"][:], np.float32)
            i = np.where(z["hours_ending"] == np.datetime64(t, "h"))[0][0]
            r = z["q"][i]
            out.append((f"{t:%Y%m%d%H}", float(np.max(np.abs(q - r))), float(abs(q[LACAP] - r[LACAP])), float(r[LACAP]),
                        bool(np.array_equal(q, r))))
    return out


def run(seg, test_h=None, chrtout=False, out_s=OUT_S, tag=None, keep_raw=False):
    bind()
    t0, t1, every, src = segments()[seg]
    if test_h: t1 = t0 + dt.timedelta(hours=test_h)
    name = tag or seg
    prov = check_restart(t0)
    rd = RUNS / name
    if rd.exists(): shutil.rmtree(rd)
    outdir = (SO / "test" / name) if (test_h or tag) else (DAILY / "_parts" / name)
    if outdir.exists(): shutil.rmtree(outdir)
    outdir.mkdir(parents=True)
    kh = int((t1 - t0).total_seconds() // 3600)
    rundir.build(rd, t0, t1, RA_FORC, t0, every or kh, chrtout=chrtout)
    p = rd / "namelist.hrldas"; p.write_text(P.setv(p.read_text(), "OUTPUT_TIMESTEP", out_s))
    log(f"{name}: {t0:%Y%m%d%H}->{t1:%Y%m%d%H} restart from {prov['producer']}, OUTPUT_TIMESTEP {out_s}, chrtout {chrtout}")
    stats = dict(days=0, min=9.0, max=-9.0, dropped=[], keep_raw=keep_raw)
    wall = run_model(rd, 4 * 3600, lambda final: reduce_pass(rd, outdir, final, out_s, stats))
    raw_mb = round(sum(f.stat().st_size for f in rd.glob("*.LDASOUT_DOMAIN2")) / 1e6, 1)
    nld = len(list(rd.glob("*.LDASOUT_DOMAIN2")))
    reduce_pass(rd, outdir, True, out_s, stats)
    fx = frxst_check(rd, t0, t1)
    info = dict(segment=name, start=f"{t0}", end=f"{t1}", output_s=out_s, model_s=wall, restart=prov, days=stats["days"],
                dropped=stats["dropped"], soil_m_min=round(stats["min"], 4), soil_m_max=round(stats["max"], 4), frxst=fx,
                raw_ldasout_left_at_end=dict(files=nld, mb=raw_mb))
    if chrtout:
        cc = chrtout_check(rd)
        info["chrtout"] = dict(hours=len(cc), bit_identical_hours=sum(c[4] for c in cc),
                               max_abs_all_reaches=max(c[1] for c in cc), max_abs_lacapilla=max(c[2] for c in cc),
                               lacapilla_q=[c[3] for c in cc][::6])
    for pat in ("*.CHRTOUT_DOMAIN1", "*.CHANOBS_DOMAIN1", "diag_hydro.*") + (() if keep_raw else ("*.LDASOUT_DOMAIN2",)):
        for f in rd.glob(pat): f.unlink()
    per = 24 * 3600 // out_s
    inst = [t0 + dt.timedelta(seconds=out_s * k) for k in range(int((t1 - t0).total_seconds() // out_s) + 1)]
    cnt = {}
    for t in inst: cnt[(t - dt.timedelta(hours=1)).date()] = cnt.get((t - dt.timedelta(hours=1)).date(), 0) + 1
    info["days_expected"] = sum(v == per for v in cnt.values())
    if not test_h and not tag:
        if not fx["ok"]: raise RuntimeError(f"frxst does not reproduce the river reanalysis: {fx}")
        if stats["days"] != info["days_expected"]: raise RuntimeError(f"{stats['days']} days reduced, {info['days_expected']} expected")
        pack(name, outdir)
        P.atomic_write(ST / f"{name}.done", info)
    else:
        P.atomic_write(SO / "test" / f"{name}.json", info)
    log(f"{name} ok: model {wall}s, {stats['days']} days, SOIL_M {stats['min']:.3f}..{stats['max']:.3f}, frxst {fx}")
    return info


def pack(seg, outdir):
    """Per-day npz of a segment -> daily/<YYYY>.npz (arrays stacked on a leading day axis), verified, parts removed."""
    fs = sorted(outdir.glob("*.npz"))
    keys = ("soil_m", "top10", "rootzone", "sat_top10", "sat_rootzone", "top10_min", "top10_max")
    zs = []
    for f in fs:
        with np.load(f) as z:                         # read fully and close (NFS: open files block rmtree)
            zs.append({k: z[k] for k in keys + ("date",)})
    s = static()
    a = {k: np.stack([z[k] for z in zs]) for k in keys}
    dates = np.array([str(z["date"]) for z in zs], "datetime64[D]")
    yr = int(str(dates[0])[:4])
    p = DAILY / f"{yr}.npz"; tmp = str(p) + ".tmp.npz"
    np.savez_compressed(tmp, dates=dates, scale=np.float32(SCALE), missing=MISS, layer_thickness_m=THICK,
                        smcmax=s["smcmax"].astype(np.float32), lat=s["lat"].astype(np.float32),
                        lon=s["lon"].astype(np.float32), segment=np.array(seg), **a)
    os.chmod(tmp, 0o644); os.replace(tmp, p)
    with np.load(p) as z:
        for k in keys:
            if not np.array_equal(z[k], a[k]): raise RuntimeError(f"{p}:{k} did not verify")
    shutil.rmtree(outdir)
    log(f"packed {seg}: {len(dates)} days {dates[0]}..{dates[-1]} -> {p} ({p.stat().st_size / 1e6:.1f} MB)")


# ---------------------------------------------------------------------------------------------------- scheduling
def squeue():
    r = subprocess.run(["squeue", "-h", "-u", "snesbitt", "-p", "node", "-o", "%i|%j|%T|%r"], capture_output=True, text=True)
    if r.returncode: raise RuntimeError("squeue failed: " + r.stderr[-200:])
    return [l.split("|") for l in r.stdout.splitlines() if l.strip()]


def capacity():
    me = os.environ.get("SOIL_SELF", "")                # the finishing job that calls launch does not count
    q = [x for x in squeue() if x[0] != me]
    soil = [x for x in q if x[1].startswith("wsoil_")]
    running = [x for x in q if x[2] in ("RUNNING", "CONFIGURING", "COMPLETING")]
    soil_pend = [x for x in soil if x[2] == "PENDING"]
    prod_wait = [x for x in q if x[2] == "PENDING" and PROD.match(x[1]) and x[3] not in ("Dependency", "BeginTime", "JobHeldUser")]
    return dict(soil=soil, running=len(running), soil_pending=len(soil_pend), prod_waiting=prod_wait)


def launch(wait=0):
    if (SO / "STOP").exists(): log("launch: STOP present"); return 0
    with open(ST / "launch.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        t_end = time.time() + wait
        while True:
            if (SO / "STOP").exists(): log("launch: STOP present"); return 0
            c = capacity()
            active = {x[1][len("wsoil_"):] for x in c["soil"]}
            todo = [s for s in segments() if not (ST / f"{s}.done").exists() and not (ST / f"{s}.failed").exists()
                    and s not in active]
            if not todo:
                if not active: log("launch: nothing left to run")
                return 0
            why = None
            if c["prod_waiting"]: why = f"production waiting {[x[1] for x in c['prod_waiting']]}"
            elif c["soil_pending"]: why = "a soil job is already pending"
            elif len(c["soil"]) >= MAXCONC: why = f"{len(c['soil'])} soil jobs active"
            elif c["running"] + 1 > MAXTOTAL: why = f"{c['running']} snesbitt node jobs running"
            if why is None:
                seg = todo[0]
                env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM_")}
                r = subprocess.run(["sbatch", "--export=NONE", "-J", f"wsoil_{seg}", str(SO / "job.sh"), seg],
                                   capture_output=True, text=True, env=env)
                log(f"launch: {seg}: {r.stdout.strip()} {r.stderr.strip()[-200:]}")
                if r.returncode: return 1
                time.sleep(15)                          # let it show up (and start) before the next decision
                continue
            if time.time() >= t_end:
                log(f"launch: not submitting ({why}); {len(todo)} segments left"); return 0
            time.sleep(120)


def status():
    for s, (t0, t1, _, _) in segments().items():
        f = ST / f"{s}.done"
        d = P.read_json(f, {}) if f.exists() else {}
        st = "done" if d else ("FAILED" if (ST / f"{s}.failed").exists() else "todo")
        print(f"{s:6s} {st:6s} {d.get('model_s', ''):>8} {d.get('days', ''):>4} "
              f"{d.get('soil_m_min', '')}..{d.get('soil_m_max', '')} frxst_ok={d.get('frxst', {}).get('ok', '')}")
    for x in capacity()["soil"]: print("job", *x)
    print(sorted(p.name for p in DAILY.glob("*.npz")))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "launch", "status"))
    ap.add_argument("seg", nargs="?")
    ap.add_argument("--test", type=int); ap.add_argument("--chrtout", action="store_true")
    ap.add_argument("--out-s", type=int, default=OUT_S); ap.add_argument("--tag"); ap.add_argument("--keep-raw", action="store_true")
    ap.add_argument("--start", help="test only: start time YYYYMMDDHH (must have a restart)")
    ap.add_argument("--wait", type=int, default=0)
    a = ap.parse_args()
    if a.cmd == "run":
        if a.start:                                      # ad-hoc test start (e.g. a 2026 daily restart)
            t = dt.datetime.strptime(a.start, "%Y%m%d%H")
            _seg = segments
            globals()["segments"] = lambda: {**_seg(), a.seg: (t, t + dt.timedelta(hours=a.test or 72), 24, "y2026")}
        try:
            run(a.seg, a.test, a.chrtout, a.out_s, a.tag, a.keep_raw); return 0
        except Exception as e:
            log(f"{a.seg} FAILED: {e!r}"[:600]); traceback.print_exc()
            if not a.test and not a.tag:
                P.atomic_write(ST / f"{a.seg}.failed", f"{dt.datetime.utcnow():%Y-%m-%dT%H:%MZ} {e!r}")
            return 1
    if a.cmd == "launch": return launch(a.wait)
    return status()


if __name__ == "__main__":
    sys.exit(main())
