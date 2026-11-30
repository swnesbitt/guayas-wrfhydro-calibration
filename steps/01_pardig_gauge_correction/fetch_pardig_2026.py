"""PARDIG-NRT 2026-01-01 onward over the Ecuador box, from the public upstream (gs://pardig_1/NRT/zarr/2026_to_present,
Google, CC BY 4.0, experimental).  Fetch logic from gauge_eval/pardig_backfill.py; box and hour convention as
pardig_hist/fetch_pardig_hist.py (rows 835:935, cols 2760:2860 of the 1801 x 3600 global grid; hourly mean of the four
frames ENDING at T (T-45, T-30, T-15, T), mm/h, NaN if any is missing).

    PYTHONNOUSERSITE=1 python -I fetch_pardig_2026.py 2026-01-01 2026-11-27     (icechunk env)
Step 1 per UTC day -> pardig2026/frames/YYYYMMDD.npz (frame times + cropped m/h frames; resumable).
Step 2 -> pardig2026/hourly.npz: times (hour ending, UTC, datetime64[h]), precip_mmh (nt, 100, 100) f4, row0/col0.
"""
import sys, os, datetime as dt, time
import numpy as np, pandas as pd, requests, numcodecs
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); OUT = f"{H}/pardig2026"; os.makedirs(f"{OUT}/frames", exist_ok=True)
GCS = "https://storage.googleapis.com"; LIST = GCS + "/storage/v1/b/pardig_1/o"; SRC = "NRT/zarr/2026_to_present"
J0, J1, I0, I1 = 835, 935, 2760, 2860
ZSTD = numcodecs.Zstd(); HTTP = requests.Session()
HTTP.mount("https://", requests.adapters.HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=3))

def published(day):
    out, tok = [], None
    while True:
        p = {"prefix": f"{SRC}/{day:%Y%m%d}", "delimiter": "/", "maxResults": 1000}
        if tok: p["pageToken"] = tok
        r = HTTP.get(LIST, params=p, timeout=60); r.raise_for_status(); d = r.json()
        out += [dt.datetime.strptime(x.rstrip("/").split("/")[-1], "%Y%m%dT%H%M%S") for x in d.get("prefixes", [])]
        tok = d.get("nextPageToken")
        if not tok: return sorted(out)

def frame(t):
    url = f"{GCS}/pardig_1/{SRC}/{t:%Y%m%dT%H%M%S}/predictions.zarr/precipitation/c/0/0"
    for k in range(5):
        try:
            r = HTTP.get(url, timeout=120)
            if r.status_code == 404: return None
            r.raise_for_status()
            return np.frombuffer(ZSTD.decode(r.content), dtype="<f4").reshape(1801, 3600)[J0:J1, I0:I1].copy()
        except Exception:
            if k == 4: return None
            time.sleep(5 * (k + 1))

def fetch(d0, d1):
    with ThreadPoolExecutor(8) as ex:
        for day in pd.date_range(d0, d1):
            f = f"{OUT}/frames/{day:%Y%m%d}.npz"
            if os.path.exists(f): continue
            ts = published(day); vals = list(ex.map(frame, ts))
            ok = [k for k, v in enumerate(vals) if v is not None]
            arr = np.stack([vals[k] for k in ok]) if ok else np.zeros((0, J1 - J0, I1 - I0), np.float32)
            tmp = f + ".tmp.npz"
            np.savez_compressed(tmp, times=np.array([ts[k] for k in ok], "datetime64[m]"), rate=arr)
            os.replace(tmp, f); print(day.date(), len(ts), "published", len(ok), "ok", flush=True)

def hourly(d0, d1):
    fr = {}
    for day in pd.date_range(d0, d1):
        z = np.load(f"{OUT}/frames/{day:%Y%m%d}.npz")
        for t, a in zip(z["times"], z["rate"]): fr[t] = a
    hours = np.arange(np.datetime64(f"{pd.Timestamp(d0):%Y-%m-%d}T01", "h"), np.datetime64(f"{pd.Timestamp(d1):%Y-%m-%d}T23", "h") + 2)
    out = np.full((len(hours), J1 - J0, I1 - I0), np.nan, np.float32)
    for h, T in enumerate(hours):
        q = [fr.get(T.astype("datetime64[m]") - np.timedelta64(m, "m")) for m in (45, 30, 15, 0)]
        if all(x is not None for x in q): out[h] = np.mean(q, axis=0) * 1000.0
    np.savez(f"{OUT}/hourly.npz", times=hours, precip_mmh=out, row0=J0, col0=I0)
    print("hourly", len(hours), "complete", int(np.isfinite(out[:, 0, 0]).sum()), flush=True)

if __name__ == "__main__":
    fetch(sys.argv[1], sys.argv[2]); hourly(sys.argv[1], sys.argv[2]); print("DONE", flush=True)
