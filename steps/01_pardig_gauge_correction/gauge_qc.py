"""Daily rain-gauge QC for the PARDIG gauge-factor refit (Steve 2026-11-29: "make sure gauge outliers are tossed out").
Gauges: CELEC daily (wrf_verif/celec/daily.parquet; local day 00-24) and INAMHI email daily (inamhi_email/daily.csv;
07-07 local, start-labeled). PARDIG-NRT hourly at the nearest 0.1 deg cell, summed over the same window.
Rules (each removal counted and written out, nothing silent):
  V1 value:   < 0, >= 300 mm/day, or sentinel 888/999/9999            -> drop value
  V2 stuck:   same nonzero value >= 3 consecutive days                 -> drop those days
  S1 spike:   gauge >= 50 mm while PARDIG < 2 mm and every neighbor gauge within 30 km < 5 mm  -> drop day
  S2 dropout: gauge == 0 while PARDIG >= 25 mm and neighbor median >= 15 mm (missing coded as 0)  -> drop day
  Y1 station-year: |robust z| of log(sum G / sum P) > 3.5 across all station-years (MAD)          -> drop station-year
  T1 station: < 30 valid days a year, or frequent rain that is mostly trace (wet-day fraction > 0.8 AND > 60% of wet days
              < 1 mm: a leaking/noisy sensor).  Frequent REAL rain is kept: the Baba/Toachi/Guayacan gauges rain on 77-80% of
              days with wet-day medians 2.8-5 mm and dry-season drizzle (garua) PARDIG misses (checked 2026-11-29).
Writes gauge_qc_daily.parquet (code, net, day, mm, sat, flags) and gauge_qc_report.json (counts, ratios before/after).
    PYTHONNOUSERSITE=1 py3 -I gauge_qc.py
"""
import json, os
import numpy as np, pandas as pd, zarr
H = os.path.dirname(os.path.abspath(__file__))
PLAT = np.arange(835, 935) / 10.0 - 90.0; PLON = np.arange(2760, 2860) / 10.0 - 360.0
# --- gauges
ce = pd.read_parquet("/data/elnino-ec/a/snesbitt/wrf_verif/celec/daily.parquet"); ce["day"] = pd.to_datetime(ce.day)
cs = pd.read_parquet("/data/elnino-ec/a/snesbitt/wrf_verif/celec/stations.parquet")
ce = ce.merge(cs[["station_id", "latitude", "longitude", "group"]], on="station_id")
ce = ce.rename(columns={"station_id": "code", "obs_mm": "mm", "latitude": "lat", "longitude": "lon"}).assign(net="celec")
ie = pd.read_csv(f"{H}/inamhi_email/daily.csv", parse_dates=["day"]).assign(net="inamhi", group="INAMHI-GYE")
G = pd.concat([ce[["code", "net", "group", "lat", "lon", "day", "mm"]], ie[["code", "net", "group", "lat", "lon", "day", "mm"]]], ignore_index=True)
G = G[G.day >= "2016-01-02"].dropna(subset=["mm", "lat", "lon"])
# --- PARDIG at gauge cells, window per network
st = G.drop_duplicates("code")[["code", "net", "lat", "lon"]].reset_index(drop=True)
st["iy"] = [int(np.abs(PLAT - a).argmin()) for a in st.lat]; st["ix"] = [int(np.abs(PLON - a).argmin()) for a in st.lon]
g = zarr.open_group(f"{H}/pardig_2016_2025_ec.zarr", mode="r"); ht = pd.to_datetime(np.asarray(g["time"][:]), unit="s")
z = np.load("/data/elnino-ec/a/snesbitt/wrfhydro/calib2/pardig2026/hourly.npz"); t2 = pd.to_datetime(z["times"])
cols = []
for y in range(2016, 2026):
    k = np.flatnonzero((ht >= f"{y}-01-01") & (ht < f"{y+1}-01-01 13:00"))
    if len(k): cols.append(pd.DataFrame(np.asarray(g["precip_mmh"][k[0]:k[-1] + 1])[:, st.iy.values, st.ix.values], index=ht[k[0]:k[-1] + 1], columns=st.code))
m2 = t2 > ht.max(); cols.append(pd.DataFrame(z["precip_mmh"][m2][:, st.iy.values, st.ix.values], index=t2[m2], columns=st.code))
ph = pd.concat(cols); ph = ph[~ph.index.duplicated()]
def daily(offset_h):   # local-day label for hour ending T: day = floor(T - offset_h)
    lab = (ph.index - pd.Timedelta(hours=offset_h)).floor("D"); cnt = ph.notna().groupby(lab).sum()
    return ph.groupby(lab).sum(min_count=1).where(cnt >= 22).stack().rename("sat").reset_index().rename(columns={"level_0": "day", "level_1": "code"})
P_ce = daily(6); P_ie = daily(13)        # CELEC 00-24 local = hours ending 06Z..05Z(+1); INAMHI 07-07 start-labeled
P_ce = P_ce[P_ce.code.isin(st.code[st.net == "celec"])]; P_ie = P_ie[P_ie.code.isin(st.code[st.net == "inamhi"])]
D = G.merge(pd.concat([P_ce, P_ie]), on=["code", "day"], how="inner")
D["flag"] = ""
def fl(mask, tag): D.loc[mask & (D.flag == ""), "flag"] = tag
fl((D.mm < 0) | (D.mm >= 300) | D.mm.isin([888, 999, 9999]), "V1")
D = D.sort_values(["code", "day"])
same = D.groupby("code").mm.transform(lambda s: s.groupby((s != s.shift()).cumsum()).transform("size"))
fl((D.mm > 0) & (same >= 3), "V2")
# neighbors (30 km) per day
from math import radians, cos
xy = st.set_index("code")[["lat", "lon"]]
nb = {c: [o for o in xy.index if o != c and np.hypot((xy.lat[o] - xy.lat[c]) * 111, (xy.lon[o] - xy.lon[c]) * 111 * cos(radians(xy.lat[c]))) <= 30] for c in xy.index}
piv = D.pivot_table(index="day", columns="code", values="mm")
nmax = pd.Series(np.nan, index=D.index); nmed = pd.Series(np.nan, index=D.index)
for c, idx in D.groupby("code").groups.items():
    n = [o for o in nb[c] if o in piv.columns]
    if not n: continue
    sub = piv[n].reindex(D.loc[idx, "day"].values)
    nmax.loc[idx] = sub.max(axis=1).values; nmed.loc[idx] = sub.median(axis=1).values
fl((D.mm >= 50) & (D.sat < 2) & (nmax < 5), "S1")
fl((D.mm == 0) & (D.sat >= 25) & (nmed >= 15), "S2")
D["year"] = D.day.dt.year
ok = D.flag == ""
sy = D[ok].groupby(["code", "year"]).agg(G=("mm", "sum"), P=("sat", "sum"), n=("mm", "size"), wet=("mm", lambda s: (s > 0.1).mean()),
                                         trace=("mm", lambda s: ((s > 0.1) & (s < 1)).sum() / max((s > 0.1).sum(), 1)))
sy["lr"] = np.log(sy.G.clip(lower=1) / sy.P.clip(lower=1))
med = sy.lr.median(); mad = 1.4826 * (sy.lr - med).abs().median(); sy["z"] = (sy.lr - med) / mad
bad_sy = sy[(sy.z.abs() > 3.5) | ((sy.wet > 0.8) & (sy.trace > 0.6)) | (sy.n < 30)]
D = D.merge(bad_sy[[]].assign(bad=1).reset_index(), on=["code", "year"], how="left")
fl(D.bad.eq(1), "Y1")
def ratios(d):
    r = {}
    for (net, wet), q in d.assign(wet=d.day.dt.month <= 5).groupby(["net", "wet"]):
        r[f"{net}_{'wet' if wet else 'dry'}"] = round(q.mm.sum() / q.sat.sum(), 3)
    for net, q in d.groupby("net"):
        r[f"{net}_all"] = round(q.mm.sum() / q.sat.sum(), 3)
        r[f"{net}_by_year"] = {int(y): round(v.mm.sum() / v.sat.sum(), 3) for y, v in q.groupby(q.day.dt.year)}
    return r
rep = dict(station_days=int(len(D)), removed=D.flag.value_counts().drop("", errors="ignore").to_dict(),
           removed_station_years=[f"{c}:{y} (z {r.z:+.1f}, wet {r.wet:.2f}, n {int(r.n)})" for (c, y), r in bad_sy.iterrows()],
           ratio_before=ratios(D), ratio_after=ratios(D[D.flag == ""]))
D.drop(columns=["bad"]).to_parquet(f"{H}/gauge_qc_daily.parquet", index=False)
json.dump(rep, open(f"{H}/gauge_qc_report.json", "w"), indent=1)
print(json.dumps({k: rep[k] for k in ("station_days", "removed")}, indent=0)); print("station-years removed:", len(bad_sy)); print(*rep["removed_station_years"][:15], sep="\n")
for k in ("celec_all", "celec_wet", "celec_dry", "inamhi_all", "inamhi_wet", "inamhi_dry"):
    print(f"{k:12s} before {rep['ratio_before'].get(k)}  after {rep['ratio_after'].get(k)}")
print("celec by year after:", rep["ratio_after"].get("celec_by_year"))
