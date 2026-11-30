"""PARDIG-NRT 2016-2025 over the Ecuador WRF d02 box, from the public time-series-chunked store
(gs://pardig_1/NRT/zarr_rechunked_as_timeseries/2016_to_2025/predictions.zarr, Google, CC BY 4.0, experimental).

    PYTHONNOUSERSITE=1 python -I fetch_pardig_hist.py            (icechunk env: zarr 3, numcodecs, requests)

Source: 15-min instantaneous rate (m/h) at the valid time, 0.1 deg global grid, chunks (all times, 5 lat, 5 lon), zstd.
Output: pardig_2016_2025_ec.zarr, precip_mmh[time, lat, lon] float32 = hourly mean rate (mm/h) of the hour ENDING at
time (the four frames at T-45, T-30, T-15, T min); NaN if any of the four frames is missing; nframes[time] = frames
present over the box. Raw tiles are cached in tiles/ (resumable).
Box: lat -6.5..3.5, lon -84..-74 (covers d02 -6.0..2.9, -83.6..-74.8).
"""
import os, sys, json, time
import numpy as np, requests, numcodecs, zarr
from concurrent.futures import ThreadPoolExecutor

H = os.path.dirname(os.path.abspath(__file__))
U = "https://storage.googleapis.com/pardig_1/NRT/zarr_rechunked_as_timeseries/2016_to_2025/predictions.zarr"
NT, NY, NX, C = 350657, 1801, 3600, 5
J0, J1 = 835, 935          # rows: (lat + 90) * 10 -> lat -6.5 .. 3.5
I0, I1 = 2760, 2860        # cols: (lon mod 360) * 10 -> lon -84 .. -74
ZSTD = numcodecs.Zstd()
S = requests.Session()
S.mount("https://", requests.adapters.HTTPAdapter(pool_connections=8, pool_maxsize=8, max_retries=5))
os.makedirs(f"{H}/tiles", exist_ok=True)


def meta(v):
    return S.get(f"{U}/{v}/zarr.json", timeout=60).json()


def arr1d(v, n):
    raw = ZSTD.decode(S.get(f"{U}/{v}/c/0", timeout=120).content)
    return np.frombuffer(raw, "<f8" if v != "time" else "<i8")[:n]


def tile(cj, ci):
    p = f"{H}/tiles/{cj}_{ci}.npy"
    if os.path.exists(p):
        return
    for k in range(6):
        try:
            r = S.get(f"{U}/precipitation/c/0/{cj}/{ci}", timeout=300); r.raise_for_status()
            a = np.frombuffer(ZSTD.decode(r.content), "<f4").reshape(NT, C, C)
            np.save(p + ".tmp.npy", a); os.replace(p + ".tmp.npy", p); return
        except Exception as e:
            print(f"tile {cj},{ci} try {k}: {e}", flush=True); time.sleep(10 * (k + 1))
    raise SystemExit(f"tile {cj},{ci} failed")


def main():
    tm = meta("time")
    assert meta("precipitation")["chunk_grid"]["configuration"]["chunk_shape"] == [NT, C, C]
    lat = arr1d("latitude", NY); lon = arr1d("longitude", NX)
    tmin = np.concatenate([arr1d_chunk(k) for k in range(int(np.ceil(NT / tm["chunk_grid"]["configuration"]["chunk_shape"][0])))])[:NT]
    t0 = np.datetime64("2016-01-01T07:45")
    times = t0 + tmin.astype("timedelta64[m]")
    cjs = range(J0 // C, (J1 - 1) // C + 1); cis = range(I0 // C, (I1 - 1) // C + 1)
    jobs = [(a, b) for a in cjs for b in cis]
    print(f"{len(jobs)} tiles, frames {times[0]} .. {times[-1]}", flush=True)
    with ThreadPoolExecutor(6) as ex:
        for n, _ in enumerate(ex.map(lambda x: tile(*x), jobs)):
            if n % 25 == 0:
                print(f"tile {n}/{len(jobs)}", flush=True)
    # hour-ending grid: frames at minute 00 close an hour; need T-45, T-30, T-15, T
    ny, nx = len(cjs) * C, len(cis) * C
    idx = {t: k for k, t in enumerate(times)}
    hours = np.arange(np.datetime64("2016-01-01T09:00"), times[-1] + np.timedelta64(1, "m"), np.timedelta64(1, "h"))
    ks = np.full((len(hours), 4), -1, np.int64)
    for h, T in enumerate(hours):
        for q, m in enumerate((45, 30, 15, 0)):
            ks[h, q] = idx.get(T - np.timedelta64(m, "m"), -1)
    out = np.full((len(hours), ny, nx), np.nan, np.float32)
    for a in cjs:
        for b in cis:
            x = np.load(f"{H}/tiles/{a}_{b}.npy", mmap_mode="r")
            xp = np.concatenate([np.asarray(x), np.full((1, C, C), np.nan, np.float32)])   # index -1 -> NaN
            blk = xp[ks].mean(axis=1) * 1000.0                                             # m/h -> mm/h, NaN if any missing
            out[:, (a - cjs[0]) * C:(a - cjs[0] + 1) * C, (b - cis[0]) * C:(b - cis[0] + 1) * C] = blk
    nfr = np.isfinite(out).reshape(len(hours), -1).all(axis=1)
    la = lat[cjs[0] * C:(cjs[-1] + 1) * C]; lo = lon[cis[0] * C:(cis[-1] + 1) * C]
    lo = np.where(lo > 180, lo - 360, lo)
    g = zarr.open_group(f"{H}/pardig_2016_2025_ec.zarr", mode="w")
    g.attrs.update(source=U, license="CC BY 4.0 (Google PARDIG, experimental)", units="mm h-1",
                   convention="hourly mean of the 4 instantaneous frames at T-45,T-30,T-15,T (hour ending T, UTC)",
                   created=time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()))
    g.create_array("time", data=hours.astype("datetime64[s]").astype("int64"), attributes={"units": "seconds since 1970-01-01"})
    g.create_array("lat", data=la); g.create_array("lon", data=lo)
    g.create_array("complete", data=nfr)
    p = g.create_array("precip_mmh", shape=out.shape, dtype="f4", chunks=(744, ny, nx), fill_value=np.nan)
    p[:] = out
    print(json.dumps({"hours": int(len(hours)), "complete_hours": int(nfr.sum()), "lat": [float(la[0]), float(la[-1])],
                      "lon": [float(lo[0]), float(lo[-1])], "mean_mm_day": float(np.nanmean(out) * 24)}))


def arr1d_chunk(k):
    return np.frombuffer(ZSTD.decode(S.get(f"{U}/time/c/{k}", timeout=120).content), "<i8")


if __name__ == "__main__":
    main()
