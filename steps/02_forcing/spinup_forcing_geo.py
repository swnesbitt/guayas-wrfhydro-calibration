"""WRF-Hydro spin-up forcing (FORC_TYP=1 hourly LDASIN) on the Guayas land grid (domain/geo_em.guayas.nc, 80 x 116):
ERA5-Land met + CHIRPS v3 daily rain shaped hourly with PDIR-Now.

    python -s spinup_forcing.py 2024-09 2026-08 OUT_DIR      (py3 env, PYTHONNOUSERSITE=1)

ERA5-Land (rri/hindcast/era5l/era5land_YYYYMM.nc, hourly 0.1 deg), bilinear to the grid:
  T2D = t2m;  PSFC = sp;  U2D/V2D = u10/v10;  Q2D from d2m and sp (Bolton saturation vapor pressure)
  SWDOWN = net solar / (1 - albedo), albedo = geo_em ALBEDO12M of the month (MODIS climatology), capped at 0.9
  LWDOWN = net thermal + 0.97 sigma T2^4  (surface temperature approximated by T2; the download has no skin T)
  ssr/str are accumulated from 00 UTC (the 00 UTC value is the previous day's total): hourly flux = difference
  from the previous hour (01 UTC = its own value), / 3600 s.
RAINRATE (mm/s) for the hour ending T = CHIRPS v3 total of T's UTC day x PDIR-Now share of that day in the hour ending
  T (same cell, both bilinear to the grid); uniform 1/24 where PDIR saw no rain that day.  CHIRPS ends 2026-08-31.
No elevation (lapse-rate) correction yet: ERA5-Land 0.1 deg vs the 3 km terrain.
"""
import datetime as dt, os, sys
import numpy as np, pandas as pd, netCDF4 as nc, xarray as xr
from scipy.interpolate import RegularGridInterpolator as RGI

H = "/data/elnino-ec/a/snesbitt/wrfhydro"
E5 = "/data/elnino-ec/a/snesbitt/rri/hindcast/era5l"
CHIRPS = "/data/gpm/a/snesbitt/chirps-v3-nwsa.zarr"
PDIR = "/data/gpm/a/snesbitt/pdirnow-nwsa.zarr"
SIG = 5.670374e-8

g = nc.Dataset(os.environ.get("WRFH_GEO", f"{H}/domain/geo_em.guayas.nc"))   # calib: grid override
LA, LO = np.asarray(g["XLAT_M"][0], np.float64), np.asarray(g["XLONG_M"][0], np.float64)
ALB = np.asarray(g["ALBEDO12M"][0], np.float32) / 100.0          # (12, ny, nx)
PTS = np.c_[LA.ravel(), LO.ravel()]
ny, nx = LA.shape
BOX = dict(lat=(LA.min() - .3, LA.max() + .3), lon=(LO.min() - .3, LO.max() + .3))


def interp(lat, lon, field):
    """bilinear from a regular lat/lon grid (any order) to the model grid; field (..., lat, lon)"""
    lat = np.asarray(lat); lon = np.asarray(lon)
    if lat[0] > lat[-1]:
        lat = lat[::-1]; field = field[..., ::-1, :]
    f = RGI((lat, lon), np.moveaxis(field, (-2, -1), (0, 1)), bounds_error=False, fill_value=None)
    out = f(PTS)
    return np.moveaxis(out.reshape(ny, nx, *out.shape[1:]), (0, 1), (-2, -1)) if out.ndim > 1 else out.reshape(ny, nx)


def era5_month(p):
    d = nc.Dataset(f"{E5}/era5land_{p.strftime('%Y%m')}.nc")
    t = pd.to_datetime(np.asarray(d["valid_time"][:]), unit="s")
    lat, lon = np.asarray(d["latitude"][:]), np.asarray(d["longitude"][:])
    v = {k: np.asarray(d[k][:], np.float64) for k in ("t2m", "d2m", "u10", "v10", "sp", "ssr", "str")}
    q = p - 1
    prev = nc.Dataset(f"{E5}/era5land_{q.strftime('%Y%m')}.nc") if os.path.exists(f"{E5}/era5land_{q.strftime('%Y%m')}.nc") else None
    for k in ("ssr", "str"):
        acc = v[k]
        last = np.asarray(prev[k][-1], np.float64) if prev is not None else acc[0] * np.nan
        before = np.concatenate([last[None], acc[:-1]])
        hr = t.hour.values
        flux = np.where((hr == 1)[:, None, None], acc, acc - before)
        v[k] = flux / 3600.0
    # ERA5-Land is land-only: sea cells are NaN.  Fill every field from the nearest land cell so the bilinear step
    # does not carry NaN into coastal model cells.
    from scipy.ndimage import distance_transform_edt
    sea = ~np.isfinite(v["t2m"][0])
    if sea.any():
        _, (iy, ix) = distance_transform_edt(sea, return_indices=True)
        for k in v:
            v[k] = v[k][:, iy, ix]
    return t, lat, lon, v


def rain_month(p, times):
    t0, t1 = times[0].floor("D"), times[-1].floor("D")
    c = xr.open_zarr(CHIRPS)["precip"].sel(latitude=slice(*BOX["lat"]), longitude=slice(*BOX["lon"]))
    if c.latitude[0] > c.latitude[-1]:
        c = xr.open_zarr(CHIRPS)["precip"].sel(latitude=slice(BOX["lat"][1], BOX["lat"][0]), longitude=slice(*BOX["lon"]))
    c = c.sel(time=slice(t0 - pd.Timedelta(days=1), t1)).load()
    pr = xr.open_zarr(PDIR)["precip"]
    latname = "latitude"
    pr = pr.sel(**{latname: slice(*BOX["lat"])} if pr[latname][0] < pr[latname][-1] else {latname: slice(BOX["lat"][1], BOX["lat"][0])})
    pr = pr.sel(longitude=slice(*BOX["lon"]), time=slice(times[0], times[-1])).load()
    cday = {pd.Timestamp(tt).floor("D"): interp(c.latitude, c.longitude, np.nan_to_num(c.sel(time=tt).values)) for tt in c.time.values}
    ph = interp(pr[latname].values, pr.longitude.values, np.nan_to_num(np.clip(pr.values, 0, None)))   # (t, ny, nx)
    ph = np.clip(ph, 0, None)
    pidx = {pd.Timestamp(tt): k for k, tt in enumerate(pr.time.values)}
    out = np.zeros((len(times), ny, nx), np.float32)
    for day in sorted({(tt - pd.Timedelta(hours=1)).floor("D") for tt in times}):          # UTC day of hours ending 01..24
        hrs = [day + pd.Timedelta(hours=h) for h in range(1, 25)]
        tot = cday.get(day)
        if tot is None:
            continue
        stack = np.array([ph[pidx[h]] if h in pidx else np.zeros((ny, nx)) for h in hrs])
        s = stack.sum(0)
        frac = np.where(s[None] > 0.01, stack / np.where(s > 0, s, 1)[None], 1 / 24.0)
        for k, h in enumerate(hrs):
            j = np.searchsorted(times, h)
            if j < len(times) and times[j] == h:
                out[j] = (np.clip(tot, 0, None) * frac[k] / 3600.0).astype(np.float32)
    return out


def write(out_dir, t, f):
    path = f"{out_dir}/{t:%Y%m%d%H}.LDASIN_DOMAIN1"
    tmp = path + ".tmp"
    with nc.Dataset(tmp, "w", format="NETCDF4") as o:
        o.createDimension("Time", None); o.createDimension("south_north", ny); o.createDimension("west_east", nx)
        for k, (arr, units) in f.items():
            x = o.createVariable(k, "f4", ("Time", "south_north", "west_east"), zlib=True, complevel=2)
            x.units = units; x[0] = arr
        o.valid_time = f"{t:%Y-%m-%d_%H:%M:%S}"; o.source = "ERA5-Land + CHIRPS v3 x PDIR-Now (spinup_forcing.py)"
    os.chmod(tmp, 0o644); os.replace(tmp, path)


def main():
    a, b, out_dir = pd.Period(sys.argv[1], "M"), pd.Period(sys.argv[2], "M"), sys.argv[3]
    os.makedirs(out_dir, exist_ok=True)
    for p in pd.period_range(a, b, freq="M"):
        t, lat, lon, v = era5_month(p)
        R = rain_month(p, pd.DatetimeIndex(t))
        alb = np.clip(ALB[p.month - 1], 0.02, 0.9)
        T2 = interp(lat, lon, v["t2m"]); TD = interp(lat, lon, v["d2m"]); SP = interp(lat, lon, v["sp"])
        U = interp(lat, lon, v["u10"]); V = interp(lat, lon, v["v10"])
        SSR = interp(lat, lon, np.nan_to_num(v["ssr"])); STR = interp(lat, lon, np.nan_to_num(v["str"]))
        e = 611.2 * np.exp(17.67 * (TD - 273.15) / (TD - 29.65))
        Q = 0.622 * e / (SP - 0.378 * e)
        SW = np.clip(SSR / (1 - alb[None]), 0, None)
        LW = STR + 0.97 * SIG * T2 ** 4
        for k, tt in enumerate(t):
            if k == 0 and p == a and tt.hour == 0:
                continue                                         # no previous hour for the very first 00 UTC flux
            write(out_dir, tt, {"T2D": (T2[k], "K"), "Q2D": (Q[k], "kg kg-1"), "PSFC": (SP[k], "Pa"),
                                "U2D": (U[k], "m s-1"), "V2D": (V[k], "m s-1"), "SWDOWN": (SW[k], "W m-2"),
                                "LWDOWN": (LW[k], "W m-2"), "RAINRATE": (R[k], "mm s^-1")})
        print(f"{p}: {len(t)} h  T2 {T2.mean() - 273.15:5.1f} C  SW {SW.mean():5.0f}  LW {LW.mean():5.0f} W/m2  "
              f"rain {R.sum(0).mean() * 3600:6.1f} mm (grid mean)", flush=True)


if __name__ == "__main__":
    main()
