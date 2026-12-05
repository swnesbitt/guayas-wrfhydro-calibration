"""Daily-mean soil-moisture climatology from the WRF-Hydro soil rerun (../daily/<YYYY>.npz), per 1 km LSM cell.

Baseline 2017-2025 (as the river climatology, clim/clim.py of reanalysis_r5v4cap; 2016 = spin-up year, 2026 incomplete).
Variables: top10 (0-10 cm volumetric, m3/m3), rootzone (0-100 cm, thickness-weighted layers 1-3), sat_top10 and
sat_rootzone (SOIL_M / smcmax of the domain's soil_properties.nc, same weighting).

Outputs (clim/):
  soil_clim.npz
    doy                 (366,)      day of year 1..366 (29 Feb = doy 60; non-leap years skip it, doy = dayofyear of a leap year)
    <var>_mean          (366,y,x)   smoothed daily-mean climatology, int16 scaled
    <var>_std           (366,y,x)   daily standard deviation of the daily mean about the smoothed mean (pooled over a
                                    +-15-day window and the 9 years, then smoothed), int16 scaled
    <var>_p10/p50/p90   (12,y,x)    percentiles of the daily means by calendar month, int16 scaled
    scale, missing      value = int16 * scale; missing = -32768 (water / no soil)
    lat, lon, smcmax, mask, years, window_days, n_harmonics
  soil_clim_summary.json  domain-mean annual cycle (top10/rootzone mean by month) and checks.
Smoothing (default): the raw day-of-year mean (9 values per doy; 2 for 29 Feb) is averaged over a centered +-15-day
circular window, weighted by sample count.  `--harmonics N` replaces it with an N-harmonic least-squares fit of the raw
day-of-year means.

Anomaly later: anom = forecast_daily_mean(var) - <var>_mean[doy]; standardized = anom / <var>_std[doy];
percentile class from the month's p10/p50/p90.
"""
import argparse, json, os
from pathlib import Path
import numpy as np

SO = Path("/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap_soil")
DAILY, OUT = SO / "daily", SO / "clim"
VARS = ("top10", "rootzone", "sat_top10", "sat_rootzone")
SCALE, MISS = 1e-4, np.int16(-32768)


def doy366(dates):
    d = dates.astype("datetime64[D]")
    y = d.astype("datetime64[Y]").astype(int) + 1970
    j = (d - d.astype("datetime64[Y]")).astype(int) + 1               # 1..365/366
    leap = (y % 4 == 0) & ((y % 100 != 0) | (y % 400 == 0))
    return np.where(~leap & (j >= 60), j + 1, j)                       # Mar 1 = 61 always


def q16(a):
    o = np.round(np.asarray(a, np.float64) / SCALE)
    return np.where(np.isfinite(o), np.clip(o, -32767, 32767), MISS).astype(np.int16)


def circ_window_mean(x, n, w):
    """x (366, ...) with n (366,) sample counts per doy (NaN-free sums); centered +-w circular window mean."""
    S = np.zeros_like(x); N = np.zeros(366)
    for k in range(-w, w + 1):
        S += np.roll(x * n.reshape(-1, *[1] * (x.ndim - 1)), k, 0); N += np.roll(n, k)
    return S / N.reshape(-1, *[1] * (x.ndim - 1))


def harmonics(x, n, nh):
    t = 2 * np.pi * (np.arange(366)) / 366.0
    A = np.column_stack([np.ones(366)] + [f(k * t) for k in range(1, nh + 1) for f in (np.cos, np.sin)])
    Aw = A[n > 0]; xs = x[n > 0].reshape(Aw.shape[0], -1)
    c, *_ = np.linalg.lstsq(Aw, np.nan_to_num(xs), rcond=None)
    return (A @ c).reshape(x.shape)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--y0", type=int, default=2017); ap.add_argument("--y1", type=int, default=2025)
    ap.add_argument("--window", type=int, default=15); ap.add_argument("--harmonics", type=int, default=0)
    a = ap.parse_args()
    years = list(range(a.y0, a.y1 + 1))
    missing = [y for y in years if not (DAILY / f"{y}.npz").exists()]
    if missing: raise SystemExit(f"missing daily/<year>.npz for {missing}")
    zs = [np.load(DAILY / f"{y}.npz") for y in years]
    dates = np.concatenate([z["dates"] for z in zs]); doy = doy366(dates)
    lat, lon, smcmax = zs[0]["lat"], zs[0]["lon"], zs[0]["smcmax"]
    out = dict(doy=np.arange(1, 367), scale=np.float32(SCALE), missing=MISS, lat=lat, lon=lon, smcmax=smcmax,
               years=np.array(years), window_days=np.int16(a.window), n_harmonics=np.int16(a.harmonics))
    summ = dict(years=years, days=int(len(dates)), window_days=a.window, harmonics=a.harmonics, vars={})
    month = dates.astype("datetime64[M]").astype(int) % 12              # 0..11
    for v in VARS:
        raw = np.concatenate([z[v] for z in zs]).astype(np.float32)
        miss = (raw == MISS).any(0)
        x = raw * np.float32(SCALE); x[:, miss] = np.nan
        ny, nx = x.shape[1:]
        s1 = np.zeros((366, ny, nx)); n = np.zeros(366)
        np.add.at(s1, doy - 1, np.nan_to_num(x)); np.add.at(n, doy - 1, 1)
        rawmean = np.where(n[:, None, None] > 0, s1 / np.maximum(n, 1)[:, None, None], 0.0)
        mean = harmonics(rawmean, n, a.harmonics) if a.harmonics else circ_window_mean(rawmean, n, a.window)
        dev2 = (x - mean[doy - 1]) ** 2
        s2 = np.zeros((366, ny, nx)); np.add.at(s2, doy - 1, np.nan_to_num(dev2))
        msd = circ_window_mean(np.where(n[:, None, None] > 0, s2 / np.maximum(n, 1)[:, None, None], 0.0), n, a.window)
        std = np.sqrt(msd * (n.sum() / max(n.sum() - 1, 1)))
        mean[:, miss] = np.nan; std[:, miss] = np.nan
        pct = np.full((3, 12, ny, nx), np.nan, np.float32)
        for m in range(12):
            pct[:, m] = np.nanpercentile(x[month == m], (10, 50, 90), axis=0)
        out[f"{v}_mean"] = q16(mean); out[f"{v}_std"] = q16(std)
        for i, p in enumerate(("p10", "p50", "p90")): out[f"{v}_p{p[1:]}"] = q16(pct[i])
        dm = np.nanmean(x, axis=(1, 2))
        summ["vars"][v] = dict(domain_mean_by_month=[round(float(np.nanmean(dm[month == m])), 4) for m in range(12)],
                               domain_min=round(float(np.nanmin(x)), 4), domain_max=round(float(np.nanmax(x)), 4),
                               median_std=round(float(np.nanmedian(std)), 4),
                               max_quantization_err=SCALE / 2)
        out["mask"] = (~miss).astype(np.uint8)
    p = OUT / "soil_clim.npz"; tmp = str(p) + ".tmp.npz"
    np.savez_compressed(tmp, **out); os.chmod(tmp, 0o644); os.replace(tmp, p)
    summ["file_mb"] = round(p.stat().st_size / 1e6, 1)
    (OUT / "soil_clim_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
