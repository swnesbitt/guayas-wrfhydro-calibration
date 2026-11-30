"""calib6: WRF-Hydro hourly LDASIN for Deffi Putri's 2002/2003 RRI calibration periods.

    WRFH_GEO=<geo_em> python -I rri_forcing.py START END OUT_DIR RAINFILE[,RAINFILE..]   (py3 env, PYTHONNOUSERSITE=1)
START/END are LDASIN hour stamps YYYYMMDDHH (inclusive).

met   ERA5-Land exactly as calib2/pardig_forcing.py "era5" (calib/spinup_forcing_geo.py: T2D, Q2D, PSFC, U2D, V2D,
      SWDOWN = ssr/(1-albedo), LWDOWN = str + 0.97 sigma T2^4), bilinear to the model grid.
rain  Deffi's IMERG Final corrected monthly with CHIRPS v3 (RRI_forcing/IMERG_RRI/rain_IMERGcorrCHIRPS_*.dat, the
      files her RRI_v3_2002_2003 config.json gives as spinup_rainfile + calibration_rainfile), RRI text grids:
        "<t_seconds> 31 37" header then 37 rows (north first) x 31 cols, mm/h; xll -81.1, yll -3.2, 0.1 deg
        (her RRI_rainfall_settings_*.json).  Hourly, start_utc = 00 UTC of the file's first day.
      RRI applies record j over (t_{j-1}, t_j] (RRI.f90: t_rain(j-1) < t <= t_rain(j)), and her writer puts IMERG hour
      k (k-th hour of the day from 00 UTC) at t = (k+1) h, so record t = file start + t: the rate of the hour ENDING
      at that time, the same convention as LDASIN here (pardig_forcing: "hour ending at T").  The t=0 record is zeros.
      Bilinear to the model grid as pardig_forcing does (calib/spinup_forcing_geo.interp); the grid is padded with its
      edge values so the ~6 km strip of the model grid south of -3.2 (outside the Guayas basin) takes the edge row
      instead of a linear extrapolation.  No PARDIG gauge factor, no other scaling.  RAINRATE = mm/h / 3600 (mm s-1).
      An hour no file covers is written as 0 and counted (only the start hour, as in RRI's t=0 zero record).
"""
import os, sys
import numpy as np, pandas as pd, netCDF4 as nc

sys.path.insert(0, "/data/elnino-ec/a/snesbitt/wrfhydro/calib")
import spinup_forcing_geo as S                                   # grid (WRFH_GEO), interp(), era5_month()

NX, NY, XLL, YLL, DX, DY = 31, 37, -81.09999465942383, -3.1999998539686203, 0.09999847412109375, 0.09999999403953552
LON = XLL + (np.arange(NX) + 0.5) * DX
LAT = YLL + (NY - 1 - np.arange(NY) + 0.5) * DY                 # row 0 = north
PLAT = np.r_[LAT[0] + 5.0, LAT, LAT[-1] - 5.0]                  # edge padding (constant beyond the grid)
PLON = np.r_[LON[0] - 5.0, LON, LON[-1] + 5.0]


def file_start(path):
    tag = os.path.basename(path).split("_")[-2]                  # rain_IMERGcorrCHIRPS_YYYYMMDD_YYYYMMDD.dat
    return pd.Timestamp(tag)


def read_rri_rain(path):
    """{hour-ending Timestamp: (37, 31) mm/h} for every record t > 0 of one RRI rain file."""
    v = np.fromstring(open(path).read(), sep=" ")
    rec = v.reshape(-1, 3 + NX * NY)
    assert (rec[:, 1] == NX).all() and (rec[:, 2] == NY).all(), path
    t0 = file_start(path)
    out = {}
    for r in rec:
        if r[0] <= 0: continue
        out[t0 + pd.Timedelta(seconds=int(r[0]))] = r[3:].reshape(NY, NX)
    return out


def main():
    t0, t1 = pd.Timestamp(sys.argv[1][:8] + "T" + sys.argv[1][8:]), pd.Timestamp(sys.argv[2][:8] + "T" + sys.argv[2][8:])
    out = sys.argv[3]; files = sys.argv[4].split(",")
    os.makedirs(out, exist_ok=True)
    rain = {}
    for f in files:
        rain.update(read_rri_rain(f)); print(f"read {f}", flush=True)
    src = "ERA5-Land met + Deffi Putri's IMERG-corrected-CHIRPS RRI rain, no scaling (calib6/rri_forcing.py)"
    nzero = 0
    for p in pd.period_range(t0.to_period("M"), t1.to_period("M"), freq="M"):
        t, lat, lon, v = S.era5_month(p)
        t = pd.DatetimeIndex(t); sel = (t >= t0) & (t <= t1)
        if not sel.any(): continue
        ts = t[sel]
        G = np.zeros((len(ts), NY + 2, NX + 2))
        for k, tt in enumerate(ts):
            g = rain.get(tt)
            if g is None: nzero += 1; continue
            G[k] = np.pad(g, 1, mode="edge")
        R = (np.clip(S.interp(PLAT, PLON, G), 0, None) / 3600.0).astype(np.float32)
        alb = np.clip(S.ALB[p.month - 1], 0.02, 0.9)
        T2 = S.interp(lat, lon, v["t2m"][sel]); TD = S.interp(lat, lon, v["d2m"][sel]); SP = S.interp(lat, lon, v["sp"][sel])
        U = S.interp(lat, lon, v["u10"][sel]); V = S.interp(lat, lon, v["v10"][sel])
        SSR = S.interp(lat, lon, np.nan_to_num(v["ssr"][sel])); STR = S.interp(lat, lon, np.nan_to_num(v["str"][sel]))
        e = 611.2 * np.exp(17.67 * (TD - 273.15) / (TD - 29.65)); Q = 0.622 * e / (SP - 0.378 * e)
        SW = np.clip(SSR / (1 - alb[None]), 0, None); LW = STR + 0.97 * S.SIG * T2 ** 4
        nw = 0
        for k, tt in enumerate(ts):
            if not np.isfinite(SW[k]).all(): continue
            path = f"{out}/{tt:%Y%m%d%H}.LDASIN_DOMAIN1"; tmp = path + ".tmp"
            with nc.Dataset(tmp, "w", format="NETCDF4") as o:
                o.createDimension("Time", None); o.createDimension("south_north", S.ny); o.createDimension("west_east", S.nx)
                for kk, (arr, units) in {"T2D": (T2[k], "K"), "Q2D": (Q[k], "kg kg-1"), "PSFC": (SP[k], "Pa"),
                                         "U2D": (U[k], "m s-1"), "V2D": (V[k], "m s-1"), "SWDOWN": (SW[k], "W m-2"),
                                         "LWDOWN": (LW[k], "W m-2"), "RAINRATE": (R[k], "mm s^-1")}.items():
                    x = o.createVariable(kk, "f4", ("Time", "south_north", "west_east"), zlib=True, complevel=2)
                    x.units = units; x[0] = arr
                o.source = src
            os.chmod(tmp, 0o644); os.replace(tmp, path); nw += 1
        print(f"{p}: {nw} h written, rain {R.sum(0).mean() * 3600:6.1f} mm (grid mean)", flush=True)
    print(f"hours with no rain record (set to 0): {nzero}", flush=True)


if __name__ == "__main__":
    main()
