"""WRF-Hydro bridge forcing from the end of the spin-up (2026-08-31) to a forecast start, on the Guayas land grid.

    python -s bridge_forcing.py 2026-09-01T01 2026-11-27T00 OUT_DIR      (py3 env, PYTHONNOUSERSITE=1)

met   ERA5-Land (as spinup_forcing.py) through 2026-10-31 23Z; after that the WRF GFS-ARG control chain: the hour ending
      T comes from the latest 00/12Z cycle with lead 7-18 h (fcsts/<c>-WRF4.7.1-GFS-GUAYAS2-ARG), else lead 19-30 h
      of the cycle before (as RRI's build_wrf_chain.py).
rain  PDIR-Now hourly before 2026-10-01; from 2026-10-01 IMERG Late V07 half-hourly on the verification 0.1 deg grid
      (wrf_verif/grid/imerg_hr/<day>.npz, verif.imerg_hourly), mean of the two half-hours; bilinear to the model grid.
"""
import datetime as dt, json, os, sys
import numpy as np, pandas as pd, netCDF4 as nc, xarray as xr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spinup_forcing as S                                     # grid, interp(), era5_month(), write()

H = S.H
P = json.load(open(f"{H}/domain/domain_plan.json"))
R = slice(P["d02_rows"][0], P["d02_rows"][1] + 1); C = slice(P["d02_cols"][0], P["d02_cols"][1] + 1)
OPER = "/data/elnino-ec/a/snesbitt/wrf_ec2/fcsts"
IMH = "/data/elnino-ec/a/snesbitt/wrf_verif/grid/imerg_hr"
G = json.load(open("/data/elnino-ec/a/snesbitt/wrf_verif/grid_scores.json"))["grid"]
GLAT, GLON = np.asarray(G["lat"]), np.asarray(G["lon"])
ERA5_END = pd.Timestamp("2026-10-31 23:00")
IMERG_FROM = pd.Timestamp("2026-10-01 01:00")
SIG = S.SIG


def wrf_met(T):
    c0 = (T - pd.Timedelta(hours=7)).floor("12h")
    for c in (c0, c0 - pd.Timedelta(hours=12)):
        f = f"{OPER}/{c:%Y%m%d%H}-WRF4.7.1-GFS-GUAYAS2-ARG/wrfout_d02_{T:%Y-%m-%d_%H}:00:00"
        if os.path.exists(f):
            with nc.Dataset(f) as d:
                g = lambda v: np.asarray(d[v][0, R, C], np.float32)
                return {"T2D": g("T2"), "Q2D": g("Q2"), "PSFC": g("PSFC"), "U2D": g("U10"), "V2D": g("V10"),
                        "SWDOWN": g("SWDOWN"), "LWDOWN": g("GLW")}, f"{c:%Y%m%d%H}"
    raise SystemExit(f"no WRF chain file for {T}")


_imc = {}
def imerg_rate(T):
    day = (T - pd.Timedelta(hours=1)).floor("D"); h = (T - pd.Timedelta(hours=1)).hour
    if day not in _imc:
        z = np.load(f"{IMH}/{day:%Y%m%d}.npz"); _imc.clear(); _imc[day] = z["hh"]
    hh = _imc[day]
    r = np.nanmean(hh[2 * h:2 * h + 2], axis=0)                    # mm/h
    return np.clip(S.interp(GLAT, GLON, np.nan_to_num(r)), 0, None) / 3600.0


def pdir_month(p, times):
    pr = xr.open_zarr(S.PDIR)["precip"]
    lat = pr["latitude"].values
    sl = slice(*S.BOX["lat"]) if lat[0] < lat[-1] else slice(S.BOX["lat"][1], S.BOX["lat"][0])
    pr = pr.sel(latitude=sl, longitude=slice(*S.BOX["lon"]), time=slice(times[0], times[-1])).load()
    out = S.interp(pr["latitude"].values, pr.longitude.values, np.nan_to_num(np.clip(pr.values, 0, None)))
    idx = {pd.Timestamp(t): k for k, t in enumerate(pr.time.values)}
    return {t: np.clip(out[idx[t]], 0, None) / 3600.0 for t in times if t in idx}


def main():
    t0, t1, out_dir = pd.Timestamp(sys.argv[1]), pd.Timestamp(sys.argv[2]), sys.argv[3]
    os.makedirs(out_dir, exist_ok=True)
    era = {}
    for p in pd.period_range(t0.to_period("M"), min(t1, ERA5_END).to_period("M"), freq="M"):
        t, lat, lon, v = S.era5_month(p)
        alb = np.clip(S.ALB[p.month - 1], 0.02, 0.9)
        T2 = S.interp(lat, lon, v["t2m"]); TD = S.interp(lat, lon, v["d2m"]); SP = S.interp(lat, lon, v["sp"])
        e = 611.2 * np.exp(17.67 * (TD - 273.15) / (TD - 29.65))
        f = {"T2D": T2, "Q2D": 0.622 * e / (SP - 0.378 * e), "PSFC": SP,
             "U2D": S.interp(lat, lon, v["u10"]), "V2D": S.interp(lat, lon, v["v10"]),
             "SWDOWN": np.clip(S.interp(lat, lon, np.nan_to_num(v["ssr"])) / (1 - alb[None]), 0, None),
             "LWDOWN": S.interp(lat, lon, np.nan_to_num(v["str"])) + 0.97 * SIG * T2 ** 4}
        for k, tt in enumerate(t):
            era[pd.Timestamp(tt)] = {n: a[k] for n, a in f.items()}
        print(f"ERA5-Land {p} read", flush=True)
    pd_rain = {}
    for p in pd.period_range(t0.to_period("M"), min(t1, IMERG_FROM - pd.Timedelta(hours=1)).to_period("M"), freq="M"):
        hrs = pd.date_range(max(t0, p.start_time), min(t1, p.end_time.floor("h"), IMERG_FROM - pd.Timedelta(hours=1)), freq="h")
        if len(hrs):
            pd_rain.update(pdir_month(p, hrs))
    units = {"T2D": "K", "Q2D": "kg kg-1", "PSFC": "Pa", "U2D": "m s-1", "V2D": "m s-1", "SWDOWN": "W m-2", "LWDOWN": "W m-2"}
    n = 0; src_m = {}; miss = 0
    for T in pd.date_range(t0, t1, freq="h"):
        if T <= ERA5_END and T in era:
            met, ms = era[T], "ERA5-Land"
        else:
            met, ms = wrf_met(T); ms = "WRF " + ms
        if T >= IMERG_FROM:
            rain = imerg_rate(T)
        else:
            rain = pd_rain.get(T)
            if rain is None:
                rain = np.zeros(S.LA.shape); miss += 1
        f = {k: (np.asarray(met[k], np.float32), units[k]) for k in units}
        f["RAINRATE"] = (rain.astype(np.float32), "mm s^-1")
        S.write(out_dir, T, f); n += 1
        src_m[ms.split()[0]] = src_m.get(ms.split()[0], 0) + 1
        if T.hour == 0 and T.day == 1:
            print(T, ms, flush=True)
    print(f"{n} hours -> {out_dir}; met sources {src_m}; rain hours missing (zero) {miss}")


if __name__ == "__main__":
    main()
