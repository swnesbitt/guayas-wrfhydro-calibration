"""Do the verif PARDIG elevation-band gauge factors (derived 2026-10-06..25 from INAMHI) hold in 2016-2026?

    python -I gauge_factor_check.py        (py3 env, PYTHONNOUSERSITE=1) -> gauge_factor_check.json, .csv

PARDIG hourly (hour ending T; pardig_hist zarr 2016-2025 + pardig2026/hourly.npz) at each gauge's nearest 0.1 deg cell.
CELEC gauges (wrf_verif/celec/daily.parquet): local day 00-24 ECT = hours ending 06Z..05Z(+1).  Elevation missing in the
  CELEC table -> lowland band (factor 1.18), as gauge_eval.  Most are in the Daule-Peripa catchment (< 500 m).
INAMHI Guayaquil-area gauges (gauge_eval/obs/inamhi_gye_daily.parquet, 2023-2026): 07-07 local, start-labeled
  = hours ending 13Z(D)..12Z(D+1).  Also lowland.
CELEC basin mean (hydro.parquet dp_precip_basin_mm, "Cuenca AArriba DP") vs the PARDIG mean over the calibration
  sub-domain catchment cells (lat -1.02..-0.18, lon -80.03..-79.13 box, all cells).
Ratio = sum(gauge) / sum(PARDIG raw) over station-days where both exist; needed factor vs the applied 1.18.
"""
import json
import numpy as np, pandas as pd, zarr
W = "/data/elnino-ec/a/snesbitt"
g = zarr.open_group(f"{W}/pardig_hist/pardig_2016_2025_ec.zarr", mode="r")
T = pd.to_datetime(np.asarray(g["time"][:]), unit="s")
z = np.load(f"{W}/wrfhydro/calib2/pardig2026/hourly.npz")
T26 = pd.to_datetime(z["times"])
st = pd.read_parquet(f"{W}/wrf_verif/celec/stations.parquet").dropna(subset=["latitude"])
ob = pd.read_parquet(f"{W}/wrf_verif/celec/daily.parquet"); ob["day"] = pd.to_datetime(ob.day)
gi = pd.read_parquet(f"{W}/gauge_eval/obs/inamhi_gye_daily.parquet"); gi["day"] = pd.to_datetime(gi.day)
si = pd.read_parquet(f"{W}/gauge_eval/obs/stations_all.parquet"); si = si[si.station_id.isin(gi.station_id.unique())]
pts = pd.concat([pd.DataFrame({"id": st.station_id, "lat": st.latitude, "lon": st.longitude}),
                 pd.DataFrame({"id": si.station_id, "lat": si.lat, "lon": si.lon})], ignore_index=True)
J = np.rint((pts.lat.values + 90) * 10).astype(int) - 835; I = np.rint((pts.lon.values % 360) * 10).astype(int) - 2760
BJ = slice(int(np.rint((-1.02 + 90) * 10)) - 835, int(np.rint((-0.18 + 90) * 10)) - 835 + 1)
BI = slice(int(np.rint((-80.03 % 360) * 10)) - 2760, int(np.rint((-79.13 % 360) * 10)) - 2760 + 1)
ser, box = [], []
P = g["precip_mmh"]
for k0 in range(0, len(T), 8760):
    blk = np.asarray(P[k0:k0 + 8760]); ser.append(blk[:, J, I]); box.append(np.nanmean(blk[:, BJ, BI], axis=(1, 2)))
p26 = z["precip_mmh"]; ser.append(p26[:, J, I]); box.append(np.nanmean(p26[:, BJ, BI], axis=(1, 2)))
TT = T.append(T26)
H = pd.DataFrame(np.concatenate(ser), index=TT, columns=pts.id.values)
B = pd.Series(np.concatenate(box), index=TT)
def daily(x, shift_h):            # hour-ending stamps -> day label, mean*24 needs all 24 hours
    lab = (x.index - pd.Timedelta(hours=shift_h, minutes=1)).normalize()
    c = x.groupby(lab).count(); s = x.groupby(lab).sum()
    return s.where(c == 24)
pc = daily(H[st.station_id], 5).stack().rename("pd").reset_index(); pc.columns = ["day", "station_id", "pd"]
pi = daily(H[si.station_id], 12).stack().rename("pd").reset_index(); pi.columns = ["day", "station_id", "pd"]
mc = ob.merge(pc, on=["day", "station_id"]).dropna(); mi = gi.rename(columns={"rain_mm": "obs_mm"}).merge(pi, on=["day", "station_id"]).dropna()
res = {"applied_lowland_factor": 1.18, "celec": {}, "inamhi_gye": {}, "celec_basin_mean": {}}
for y, d in mc.groupby(mc.day.dt.year):
    res["celec"][int(y)] = {"n_station_days": len(d), "n_stations": int(d.station_id.nunique()), "ratio_gauge_over_pardig": round(d.obs_mm.sum() / d.pd.sum(), 3),
                            "wet_season_JFMA": round(d[d.day.dt.month <= 4].obs_mm.sum() / d[d.day.dt.month <= 4].pd.sum(), 3)}
for y, d in mi.groupby(mi.day.dt.year):
    res["inamhi_gye"][int(y)] = {"n_station_days": len(d), "ratio_gauge_over_pardig": round(d.obs_mm.sum() / d.pd.sum(), 3)}
hy = pd.read_parquet(f"{W}/wrf_verif/celec/hydro.parquet")[["day", "dp_precip_basin_mm"]]; hy["day"] = pd.to_datetime(hy.day)
bd = daily(B, 5).rename("pd").reset_index().rename(columns={"index": "day"}); bd.columns = ["day", "pd"]
mb = hy.merge(bd, on="day").dropna()
for y, d in mb.groupby(mb.day.dt.year):
    res["celec_basin_mean"][int(y)] = {"n_days": len(d), "ratio": round(d.dp_precip_basin_mm.sum() / d.pd.sum(), 3),
                                        "r_daily": round(float(np.corrcoef(d.dp_precip_basin_mm, d.pd)[0, 1]), 3)}
allc = mc[mc.day.dt.year <= 2025]
res["celec_2016_2025_all"] = round(allc.obs_mm.sum() / allc.pd.sum(), 3)
res["celec_2026"] = round(mc[mc.day.dt.year == 2026].obs_mm.sum() / mc[mc.day.dt.year == 2026].pd.sum(), 3)
json.dump(res, open("gauge_factor_check.json", "w"), indent=1)
print(json.dumps(res, indent=1))
