"""WRF-Hydro hourly LDASIN forcing with gauge-scaled PARDIG rain.

    WRFH_GEO=<geo_em> python -s pardig_forcing.py START END OUT_DIR era5          (py3 env, PYTHONNOUSERSITE=1)
    WRFH_GEO=<geo_em> python -s pardig_forcing.py START END OUT_DIR DIR1[,DIR2..]
START/END are hour stamps YYYYMMDDHH (inclusive).

met   "era5": ERA5-Land exactly as forcing/spinup_forcing.py (via calib/spinup_forcing_geo.py; grid from WRFH_GEO).
      DIRs: copy the existing LDASIN file of that hour from the first DIR that has it and replace RAINRATE only
      (used for 2026 on the full domain: forcing/spinup through 2026-08, forcing/bridge after).
rain  PARDIG-NRT hourly mean rate of the hour ENDING at T (four 15-min frames T-45..T, mm/h):
        <= 2025-12-31 23Z  /data/elnino-ec/a/snesbitt/pardig_hist/pardig_2016_2025_ec.zarr
        >= 2026-01-01 00Z  calib2/pardig2026/hourly.npz (fetch_pardig_2026.py)
      Both on rows 835:935 / cols 2760:2860 of the PARDIG 0.1 deg grid (lat -6.5..3.4, lon -84..-74.1).
      Bilinear to the model grid, then x the verif elevation-band gauge factor of the model cell's HGT_M
      (wrf-verif config.PARDIG_ADJ_BANDS: <=500 m 1.18, <=1500 1.21, <=2500 1.27, above 1.74), as gauge_eval's
      "PARDIG gauge-scaled" (there by station elevation).  RAINRATE = mm/h / 3600 (mm s-1).
      An hour PARDIG lacks (any of its four frames missing): gaps <= 3 h are filled linearly in time from the
      neighboring complete hours; longer gaps are written as 0 and counted in the log.
      Sensitivity only: env PARDIG_EXTRA_SCALE (default 1) multiplies the gauge-scaled rain (e.g. 1.17 = the CELEC
      2016-2025 gauge/PARDIG ratio 1.38 instead of the verif lowland factor 1.18; calib2/gauge_factor_check.json).
"""
import os, sys, shutil
import numpy as np, pandas as pd, netCDF4 as nc

sys.path.insert(0, "/data/elnino-ec/a/snesbitt/wrfhydro/calib")
import spinup_forcing_geo as S                                   # grid (WRFH_GEO), interp(), era5_month()

HIST = "/data/elnino-ec/a/snesbitt/pardig_hist/pardig_2016_2025_ec.zarr"
N26 = "/data/elnino-ec/a/snesbitt/wrfhydro/calib2/pardig2026/hourly.npz"
ADJ = ((500, 1.18), (1500, 1.21), (2500, 1.27), (99999, 1.74))
PLAT = (np.arange(835, 935) / 10.0 - 90.0)
PLON = (np.arange(2760, 2860) / 10.0 - 360.0)
HGT = np.asarray(nc.Dataset(os.environ["WRFH_GEO"])["HGT_M"][0], np.float64)
FAC = (np.array([f for _, f in ADJ])[np.searchsorted([e for e, _ in ADJ], HGT)] * float(os.environ.get("PARDIG_EXTRA_SCALE", "1"))).astype(np.float32)
SPLIT = pd.Timestamp("2026-01-01 00:00")


def pardig(times):
    """(nt, 100, 100) mm/h for the hours ending at `times` (DatetimeIndex, UTC naive); NaN where missing."""
    out = np.full((len(times), 100, 100), np.nan, np.float32)
    old = times < SPLIT
    if old.any():
        import zarr
        g = zarr.open_group(HIST, mode="r")
        ht = pd.to_datetime(np.asarray(g["time"][:]), unit="s")
        k = ht.get_indexer(times[old]); ok = k >= 0
        if ok.any():
            k0, k1 = k[ok].min(), k[ok].max() + 1
            blk = np.asarray(g["precip_mmh"][k0:k1])
            out[np.flatnonzero(old)[ok]] = blk[k[ok] - k0]
    if (~old).any():
        z = np.load(N26)
        ht = pd.to_datetime(z["times"]); k = ht.get_indexer(times[~old]); ok = k >= 0
        out[np.flatnonzero(~old)[ok]] = z["precip_mmh"][k[ok]]
    return out


def rain(times, log):
    p = pardig(times)
    bad = ~np.isfinite(p).all(axis=(1, 2))
    if bad.any():                                              # short gaps: linear in time; long: 0
        good = np.flatnonzero(~bad); nfill = nzero = 0
        for j in np.flatnonzero(bad):
            a = good[good < j]; b = good[good > j]
            if len(a) and len(b) and b[0] - a[-1] <= 4:
                w = (j - a[-1]) / (b[0] - a[-1]); p[j] = (1 - w) * p[a[-1]] + w * p[b[0]]; nfill += 1
            else:
                p[j] = 0.0; nzero += 1
        log(f"  PARDIG missing hours: {nfill} interpolated, {nzero} set to 0")
    r = np.clip(S.interp(PLAT, PLON, np.clip(p, 0, None)), 0, None) * FAC[None]   # (nt, ny, nx)
    return (r / 3600.0).astype(np.float32)


def write(path, f, src):
    tmp = path + ".tmp"
    with nc.Dataset(tmp, "w", format="NETCDF4") as o:
        o.createDimension("Time", None); o.createDimension("south_north", S.ny); o.createDimension("west_east", S.nx)
        for k, (arr, units) in f.items():
            x = o.createVariable(k, "f4", ("Time", "south_north", "west_east"), zlib=True, complevel=2)
            x.units = units; x[0] = arr
        o.source = src
    os.chmod(tmp, 0o644); os.replace(tmp, path)


def main():
    t0, t1 = pd.Timestamp(sys.argv[1][:8] + "T" + sys.argv[1][8:]), pd.Timestamp(sys.argv[2][:8] + "T" + sys.argv[2][8:])
    out, met = sys.argv[3], sys.argv[4]
    os.makedirs(out, exist_ok=True)
    log = lambda s: print(s, flush=True)
    src = "met + gauge-scaled PARDIG-NRT (calib2/pardig_forcing.py)"
    for p in pd.period_range(t0.to_period("M"), t1.to_period("M"), freq="M"):
        if met == "era5":
            t, lat, lon, v = S.era5_month(p)
            t = pd.DatetimeIndex(t)
        else:
            t = pd.date_range(max(p.start_time, t0), min(p.end_time.floor("h"), t1), freq="h")
        sel = (t >= t0) & (t <= t1)
        if not sel.any():
            continue
        R = rain(t[sel], log)
        if met == "era5":
            alb = np.clip(S.ALB[p.month - 1], 0.02, 0.9)
            T2 = S.interp(lat, lon, v["t2m"][sel]); TD = S.interp(lat, lon, v["d2m"][sel]); SP = S.interp(lat, lon, v["sp"][sel])
            U = S.interp(lat, lon, v["u10"][sel]); V = S.interp(lat, lon, v["v10"][sel])
            SSR = S.interp(lat, lon, np.nan_to_num(v["ssr"][sel])); STR = S.interp(lat, lon, np.nan_to_num(v["str"][sel]))
            e = 611.2 * np.exp(17.67 * (TD - 273.15) / (TD - 29.65)); Q = 0.622 * e / (SP - 0.378 * e)
            SW = np.clip(SSR / (1 - alb[None]), 0, None); LW = STR + 0.97 * S.SIG * T2 ** 4
            for k, tt in enumerate(t[sel]):
                if not np.isfinite(SW[k]).all():
                    continue                                   # 00 UTC flux of a month with no previous file
                write(f"{out}/{tt:%Y%m%d%H}.LDASIN_DOMAIN1",
                      {"T2D": (T2[k], "K"), "Q2D": (Q[k], "kg kg-1"), "PSFC": (SP[k], "Pa"), "U2D": (U[k], "m s-1"),
                       "V2D": (V[k], "m s-1"), "SWDOWN": (SW[k], "W m-2"), "LWDOWN": (LW[k], "W m-2"),
                       "RAINRATE": (R[k], "mm s^-1")}, src)
        else:
            dirs = met.split(","); nmiss = 0
            for k, tt in enumerate(t[sel]):
                name = f"{tt:%Y%m%d%H}.LDASIN_DOMAIN1"
                s = next((f"{d}/{name}" for d in dirs if os.path.exists(f"{d}/{name}")), None)
                if s is None:
                    nmiss += 1; continue
                tmp = f"{out}/{name}.tmp"; shutil.copyfile(s, tmp)
                with nc.Dataset(tmp, "a") as o:
                    o["RAINRATE"][0] = R[k]; o.source = src
                os.chmod(tmp, 0o644); os.replace(tmp, f"{out}/{name}")
            if nmiss: log(f"  {nmiss} hours had no met file")
        log(f"{p}: {sel.sum()} h  rain {R.sum(0).mean() * 3600:6.1f} mm (grid mean)")


if __name__ == "__main__":
    main()
