"""Wet-season check of the PARDIG gauge-scaling factor with the INAMHI daily rain sent by email on 27/11/2026
(inamhi_email/daily.csv; 31 Guayas stations, 2023-01 .. 2026-06). PARDIG-NRT hourly (pardig_2016_2025_ec.zarr,
wrfhydro/calib2/pardig2026/hourly.npz), nearest 0.1 deg cell, summed 12Z-12Z UTC (= 07-07 local, INAMHI day, labeled
by the starting day; daily r 0.78 vs 0.27 with end-day labels). Ratio G/P per station, per season (wet Jan-May vs dry Jun-Dec) and per year, against the current
logistic factor f(z) (verif config.PARDIG_ADJ_LOGISTIC, fit on Oct 2026 gauges only).
    PYTHONNOUSERSITE=1 py3 -I wetseason_gauge_check.py  -> wetseason_gauge_check.json, wetseason_gauge_check.csv
"""
import json, os
import numpy as np, pandas as pd, zarr
H = os.path.dirname(os.path.abspath(__file__))
x = pd.read_csv(f"{H}/inamhi_email/daily.csv", parse_dates=["day"])
meta = pd.read_parquet("/data/accp/a/snesbitt/gauge-ec/meta/stations_current.parquet")[["code", "elevation"]].drop_duplicates("code")
st = x.groupby("code").agg(name=("name", "first"), lon=("lon", "first"), lat=("lat", "first")).reset_index().merge(meta, on="code", how="left")
PLAT = np.arange(835, 935) / 10.0 - 90.0; PLON = np.arange(2760, 2860) / 10.0 - 360.0
st["iy"] = [int(np.abs(PLAT - la).argmin()) for la in st.lat]; st["ix"] = [int(np.abs(PLON - lo).argmin()) for lo in st.lon]
g = zarr.open_group("/data/elnino-ec/a/snesbitt/pardig_hist/pardig_2016_2025_ec.zarr", mode="r")
ht = pd.to_datetime(np.asarray(g["time"][:]), unit="s")
sel = (ht >= "2022-12-31 13:00") & (ht <= "2026-01-01 12:00"); k = np.flatnonzero(sel)
blk = np.asarray(g["precip_mmh"][k[0]:k[-1] + 1])[:, st.iy.values, st.ix.values]           # (nt, nst)
p1 = pd.DataFrame(blk, index=ht[k[0]:k[-1] + 1], columns=st.code)
z = np.load("/data/elnino-ec/a/snesbitt/wrfhydro/calib2/pardig2026/hourly.npz")
t2 = pd.to_datetime(z["times"]); m2 = t2 >= "2026-01-01 13:00"
p2 = pd.DataFrame(z["precip_mmh"][m2][:, st.iy.values, st.ix.values], index=t2[m2], columns=st.code)
ph = pd.concat([p1, p2]); ph = ph[~ph.index.duplicated()]
# hour ending T belongs to the INAMHI day that starts at 12Z (07 local) of (T - 13 h).date, labeled by that start day
lab = (ph.index - pd.Timedelta(hours=13)).floor("D")
cnt = ph.notna().groupby(lab).sum(); pd_ = ph.groupby(lab).sum(min_count=1).where(cnt >= 22)
pdl = pd_.stack().rename("sat").reset_index().rename(columns={"level_0": "day"})
m = x.merge(pdl, on=["day", "code"]).dropna()
m["wet"] = m.day.dt.month <= 5
lo, hi, z0, s = 1.19, 2.0, 2845.0, 229.0
st["f_logistic"] = lo + (hi - lo) / (1 + np.exp(-(st.elevation.fillna(0) - z0) / s))
def ratio(d): return pd.Series(dict(G=d.mm.sum(), P=d.sat.sum(), n=len(d), ratio=d.mm.sum() / d.sat.sum() if d.sat.sum() > 0 else np.nan,
                                     r=np.corrcoef(d.mm, d.sat)[0, 1] if len(d) > 5 else np.nan))
per = m.groupby(["code", "wet"]).apply(ratio).reset_index().merge(st[["code", "name", "elevation", "f_logistic"]], on="code")
per.round(3).to_csv(f"{H}/wetseason_gauge_check.csv", index=False)
tot = m.groupby("wet").apply(ratio); yr = m.groupby([m.day.dt.year, "wet"]).apply(ratio)
out = dict(stations=int(st.code.nunique()), station_days=int(len(m)), elev_median=float(st.elevation.median()),
           elev_max=float(st.elevation.max()), f_logistic_median=round(float(st.f_logistic.median()), 3),
           pooled=tot.round(3).reset_index().to_dict("records"), by_year=yr.round(3).reset_index().to_dict("records"))
json.dump(out, open(f"{H}/wetseason_gauge_check.json", "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float)[:2500])
w = per[per.wet & (per.n >= 60)]; print("wet-season per-station ratio: median %.2f  IQR %.2f-%.2f  (n=%d)" % (w.ratio.median(), w.ratio.quantile(.25), w.ratio.quantile(.75), len(w)))
