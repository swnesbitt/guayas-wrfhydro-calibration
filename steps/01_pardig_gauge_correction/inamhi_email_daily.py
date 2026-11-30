"""Tidy the INAMHI daily rain sent to the Prefectura (email 27/11/2026, inamhi_email/DATOS-GYE-YYYY.xlsx): one sheet per
month, rows = stations (code, lon, lat, name, day 1..N, then monthly summaries). 'T' (trace) -> 0, blanks -> NaN.
Day convention of INAMHI climatological stations: 07:00 to 07:00 local (12Z to 12Z UTC), labeled by the STARTING day (verified against PARDIG: daily r 0.78 vs 0.27).
    PYTHONNOUSERSITE=1 wrfh_gis-python -I inamhi_email_daily.py  -> inamhi_email/daily.csv (code, name, lon, lat, day, mm)
"""
import glob, os, re, calendar
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); D = f"{H}/inamhi_email"
MES = {m: i for i, m in enumerate(["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"], 1)}
rows = []
for f in sorted(glob.glob(f"{D}/DATOS*GYE*.xlsx")):
    yr = int(re.search(r"(20\d\d)", os.path.basename(f)).group(1))
    for sh, df in pd.read_excel(f, sheet_name=None, header=None).items():
        mon = next((v for k, v in MES.items() if k in sh.upper()), None)
        if mon is None: continue
        nd = calendar.monthrange(yr, mon)[1]
        for _, r in df.iterrows():
            code = str(r[0]).strip()
            if not re.match(r"^M\d{4}$", code): continue
            for d in range(1, nd + 1):
                v = r[3 + d] if 3 + d in r.index else np.nan
                if isinstance(v, str): v = 0.0 if v.strip().upper() == "T" else pd.to_numeric(v.strip().replace(",", "."), errors="coerce")
                rows.append((code, str(r[3]).strip(), float(r[1]), float(r[2]), pd.Timestamp(yr, mon, d), v))
x = pd.DataFrame(rows, columns=["code", "name", "lon", "lat", "day", "mm"]).dropna(subset=["mm"])
x = x[(x.mm >= 0) & (x.mm < 500)]
x.to_csv(f"{D}/daily.csv", index=False)
print(len(x), "station-days;", x.code.nunique(), "stations;", x.day.min().date(), "..", x.day.max().date())
print(x.groupby(x.day.dt.year).mm.agg(["size", "mean"]).round(2).to_string())
