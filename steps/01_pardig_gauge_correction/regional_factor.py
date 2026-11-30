"""calib5 regional PARDIG gauge factor: station ratios -> Gaussian-kernel field -> leave-one-out check.

RECONSTRUCTED for this repository (2026-11-29). The live factor (calib5/pardig_factor.npz, pardig_factor.json,
station_ratios.csv, written 2026-11-29 13:10) was computed interactively and no script was saved. This file rebuilds it
from the documented method:

  1. Station ratios. From the QC'd daily gauge/PARDIG pairs (pardig_hist/gauge_qc_daily.parquet, rows with an empty
     flag only), per station: n valid days, gs/ps = gauge and raw PARDIG totals (all months), gw/pw = Jan-May totals,
     r_all = gs/ps, r_wet = gw/pw. Stations with fewer than MIN_DAYS valid days are dropped.
     This reproduces the live station_ratios.csv exactly (54 stations, same n and totals).
  2. Field. On the WRF-Hydro land grid (geo_em.guayas.nc, 116 x 80):
        G(x) = exp( [sum_i w_i(x) log r_wet_i + w0 log 1.18] / [sum_i w_i(x) + w0] ),  w_i = exp(-d_i^2 / (2 L^2))
     with L = 40 km and w0 = 0.1, so G -> 1.18 (the lowland band factor) far from gauges. The elevation shape is kept:
        F(x) = G(x) * band(HGT_M(x)) / 1.18,   band = 1.18 / 1.21 / 1.27 / 1.74 below 500 / 1500 / 2500 m / above.
  3. Leave-one-out. For each station, rebuild G at the station's location without that station; gauge/model =
     r_wet / (G_loo * band / 1.18). Report the median per station group (BABA, DAULE PERIPA, INAMHI-GYE).
     "Before" = r_wet / band (the elevation-band factor alone).

Agreement with the live pardig_factor.npz: station ratios exact; F median ratio 1.0008, 99th percentile |rel diff| 2.9 %,
max |diff| 0.067 (3.6 %) at one high-elevation cell. LOO: this script 1.077 / 0.956 / 0.996, live 1.083 / 0.964 / 0.996;
before 1.252 / 1.059 / 0.977 (live 1.25 / 1.06 / 0.98). The small residual is in the smoothing (distance or weighting detail), not the elevation shape.
Treat the archived pardig_factor.npz (results/) as authoritative; use this script to understand or regenerate it.

    PYTHONNOUSERSITE=1 python -I regional_factor.py [OUT_DIR]      (py3 env)
      -> OUT_DIR/station_ratios.csv (PRIVATE: gauge totals, never commit), pardig_factor.npz, pardig_factor.json
"""
import json, os, sys
import numpy as np, pandas as pd, netCDF4 as nc

QC = "/data/elnino-ec/a/snesbitt/pardig_hist/gauge_qc_daily.parquet"
GEO = "/data/elnino-ec/a/snesbitt/wrfhydro/domain/geo_em.guayas.nc"
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
L_KM, W0, PRIOR, MIN_DAYS = 40.0, 0.1, 1.18, 365
ADJ = ((500, 1.18), (1500, 1.21), (2500, 1.27), (99999, 1.74))


def band(h):
    return np.array([f for _, f in ADJ])[np.searchsorted([e for e, _ in ADJ], h)]


def station_ratios():
    q = pd.read_parquet(QC)
    q = q[q.flag == ""]
    wet = q[q.day.dt.month <= 5]
    meta = q.groupby("code").agg(net=("net", "first"), group=("group", "first"), lat=("lat", "first"), lon=("lon", "first"))
    a = q.groupby("code").agg(n=("mm", "size"), gs=("mm", "sum"), ps=("sat", "sum"))
    w = wet.groupby("code").agg(gw=("mm", "sum"), pw=("sat", "sum"))
    s = meta.join(a).join(w).reset_index()
    s = s[s.n >= MIN_DAYS].copy()
    s["r_all"] = s.gs / s.ps
    s["r_wet"] = s.gw / s.pw
    return s


def kernel_G(s, lat, lon):
    num = np.zeros_like(lat); den = np.zeros_like(lat)
    for _, r in s.iterrows():
        dy = (lat - r.lat) * 111.2
        dx = (lon - r.lon) * 111.2 * np.cos(np.radians(lat))
        w = np.exp(-(dx * dx + dy * dy) / (2 * L_KM ** 2))
        num += w * np.log(r.r_wet); den += w
    return np.exp((num + W0 * np.log(PRIOR)) / (den + W0))


def main():
    g = nc.Dataset(GEO)
    lat = np.asarray(g["XLAT_M"][0], np.float64); lon = np.asarray(g["XLONG_M"][0], np.float64)
    hgt = np.asarray(g["HGT_M"][0], np.float64)
    B = band(hgt)
    s = station_ratios()
    F = (kernel_G(s, lat, lon) * B / PRIOR).astype(np.float32)

    def at(field, la, lo):
        k = np.unravel_index(np.argmin((lat - la) ** 2 + (lon - lo) ** 2), lat.shape)
        return float(field[k])

    loo, before = {}, {}
    s = s.reset_index(drop=True)
    s["b"] = [at(B, r.lat, r.lon) for _, r in s.iterrows()]
    g_loo = []
    for i, r in s.iterrows():                      # leave one station out, kernel evaluated at the station
        o = s.drop(i)
        dy = (o.lat - r.lat) * 111.2; dx = (o.lon - r.lon) * 111.2 * np.cos(np.radians(r.lat))
        w = np.exp(-(dx * dx + dy * dy) / (2 * L_KM ** 2))
        g_loo.append(np.exp(((w * np.log(o.r_wet)).sum() + W0 * np.log(PRIOR)) / (w.sum() + W0)))
    s["gm_loo"] = s.r_wet / (np.array(g_loo) * s.b / PRIOR)
    s["gm_before"] = s.r_wet / s.b
    for grp, q in s.groupby("group"):
        loo[grp] = round(float(q.gm_loo.median()), 3); before[grp] = round(float(q.gm_before.median()), 3)

    os.makedirs(OUT, exist_ok=True)
    s.to_csv(f"{OUT}/station_ratios.csv", index=False)
    np.savez(f"{OUT}/pardig_factor.npz", F=F, L=np.int64(L_KM), w0=np.float64(W0))
    info = {"L_km": int(L_KM), "w0": W0, "loo": loo, "loo_before_band_only": before, "stations": int(len(s)),
            "F_range": [round(float(F.min()), 3), round(float(F.max()), 3)],
            "method": "Gaussian-kernel smooth of station log(gauge/PARDIG) Jan-May ratios (QC gauge_qc_daily), "
                      "prior x1.18 far from gauges, times elevation shape band/1.18"}
    json.dump(info, open(f"{OUT}/pardig_factor.json", "w"), indent=1)
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
