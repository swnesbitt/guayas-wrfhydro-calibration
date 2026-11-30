"""ERA5-Land hourly DOWNWARD radiation for WRF-Hydro forcing over the Guayas domain, one file per month:
surface_solar_radiation_downwards (ssrd) and surface_thermal_radiation_downwards (strd), accumulated from 00 UTC
like ssr/str.  Same area as rri/hindcast/era5l/download.py, which has only the net terms.  Replaces the net-based
approximation in forcing/spinup_forcing.py.  2 requests in flight (the RRI hindcast download runs 4 at the same
time), newest month first; existing months skipped.   usage: download.py 2000-05 2026-10"""
import sys, calendar, cdsapi, pandas as pd
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
D = Path(__file__).resolve().parent
VARS = ['surface_solar_radiation_downwards', 'surface_thermal_radiation_downwards']
def one(p):
    out = D / f'era5land_rad_{p.year}{p.month:02d}.nc'
    if out.exists() and out.stat().st_size > 1e5: return f'skip {out.name}'
    for k in range(3):
        try:
            cdsapi.Client(quiet=True).retrieve('reanalysis-era5-land', {
                'variable': VARS, 'year': str(p.year), 'month': f'{p.month:02d}',
                'day': [f'{d:02d}' for d in range(1, calendar.monthrange(p.year, p.month)[1] + 1)],
                'time': [f'{h:02d}:00' for h in range(24)], 'area': [0.8, -81.4, -3.4, -78.3],
                'data_format': 'netcdf', 'download_format': 'unarchived'}, str(out) + '.part')
            Path(str(out) + '.part').rename(out); return f'saved {out.name}'
        except Exception as e: err = e
    return f'FAIL {out.name}: {err}'
months = list(pd.period_range(sys.argv[1], sys.argv[2], freq='M'))[::-1]
with ThreadPoolExecutor(2) as ex:
    for r in ex.map(one, months): print(r, flush=True)
print('ALL DONE', flush=True)
