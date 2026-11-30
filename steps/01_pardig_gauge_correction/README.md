# Step 01: Gauge correction of PARDIG (regional factor)

**Purpose:** PARDIG-NRT underestimates rain gauges in the Guayas basin, more so in the Andes. This step builds the rain
factor that the PARDIG calibration applies to raw PARDIG: the elevation-band factor, reshaped by a smooth regional field fitted to
quality-controlled gauges. Everything downstream (forcing, calibration) depends on it, so it comes first.

The method has six parts, in order:

| # | What | Script | Output (live, keeling) |
|---|---|---|---|
| 1a | Fetch PARDIG-NRT 2016–2025 over Ecuador | `fetch_pardig_hist.py` via `fetch.sh` | `pardig_hist/pardig_2016_2025_ec.zarr` (383 MB) |
| 1b | Fetch PARDIG-NRT 2026 onward | `fetch_pardig_2026.py` | `wrfhydro/calib2/pardig2026/hourly.npz` (184 MB) |
| 2 | Gauge QC, paired with PARDIG at each gauge | `gauge_qc.py` (needs `inamhi_email_daily.py` first) | `pardig_hist/gauge_qc_daily.parquet`, `gauge_qc_report.json` |
| 3 | Station gauge/PARDIG ratios | `regional_factor.py` (part 1); `gauge_factor_check.py` and `wetseason_gauge_check.py` (yearly and seasonal checks) | `station_ratios.csv` (**private**) |
| 4 | Elevation-band factor | fixed values (see below); `fit_logistic_factor.py` is the verification-only smooth version | none |
| 5 | Regional kernel factor and leave-one-out check | `regional_factor.py` (parts 2–3) | `pardig_factor.npz`, `pardig_factor.json` |
| 6 | Justification figure | none: made by hand on 2026-11-29 from parts 2–4 | `results/fig_pardig_justification.png` |

## 1. Fetch PARDIG-NRT

PARDIG-NRT is Google's experimental near-real-time precipitation product: a 0.1° global grid every 15 minutes, published under CC BY 4.0
in the public bucket `gs://pardig_1/NRT/`. No account is needed.

```bash
# 2016-2025 from the time-series-chunked store (resumable; raw tiles cached in tiles/)
sbatch fetch.sh                                     # node partition, 1 task x 8 cpu, 24 GB, 12 h limit
# 2026 onward from the per-time store
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/icechunk/bin/python -I fetch_pardig_2026.py 2026-01-01 2026-11-27
```

- **Box:** rows 835:935 and columns 2760:2860 of the 1801 × 3600 grid (lat −6.5 to 3.4, lon −84 to −74.1).
- **Hourly value:** the mean rate (mm/h) of the four 15-minute frames ending at T (T−45, T−30, T−15, T). It is NaN if any frame is missing.
- **Runtime:** the 2016–2025 fetch is a few hours. 2026 takes under an hour per year of data.
- **Check:** `zarr.open_group(...)["precip_mmh"].shape` is (hours, 100, 100), and `nframes` is 4 on almost every hour.

## 2. Gauge QC (`gauge_qc.py`)

**Gauges:**
- CELEC daily rain (local day 00–24), mostly in the upper Daule and Baba catchments.
- INAMHI daily rain for the Guayaquil area, sent to the Prefectura by email on 27/11/2026.
  - `inamhi_email_daily.py` turns the xlsx files into `inamhi_email/daily.csv`.
  - INAMHI days run 07–07 local and are labeled by the starting day.

**Both are private.** See [DATA.md](../../DATA.md).

PARDIG is taken at the nearest 0.1° cell and summed over the gauge's own day window.

| Rule | Removed | Station-days |
|---|---|---|
| V1 value | < 0, ≥ 300 mm/day, sentinels 888/999/9999 | 1 |
| V2 stuck | same nonzero value ≥ 3 days in a row | 273 |
| S1 spike | gauge ≥ 50 mm, PARDIG < 2 mm, every neighbor within 30 km < 5 mm | 5 |
| S2 dropout | gauge 0, PARDIG ≥ 25 mm, neighbor median ≥ 15 mm | 14 |
| Y1 station-year | robust \|z\| of log(ΣG/ΣP) > 3.5; or > 80 % wet days with > 60 % of them under 1 mm; or < 30 valid days | 1,450 |

Of 111,482 station-days, 1,743 were removed. The ratios barely moved: CELEC 1.362 → 1.363 overall and 1.325 Jan–May;
INAMHI 1.21 → 1.19.

```bash
cd /data/elnino-ec/a/snesbitt/pardig_hist
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I gauge_qc.py     # login node, ~5 min, < 8 GB
```

**Check:** compare the removal counts in `gauge_qc_report.json` with the table above. Rows with `flag == ""` are the clean ones.

## 3. Station ratios

Only rows with an empty flag are used. For each station:
- n valid days;
- gs and ps, the gauge and raw-PARDIG totals;
- gw and pw, the same totals for January–May;
- r_all = gs/ps and r_wet = gw/pw.

Stations with fewer than 365 valid days are dropped, which leaves 54 stations (30 CELEC, 24 INAMHI). The PARDIG calibration uses
**r_wet**, because the calibration scores January–May.

The station table holds gauge totals and coordinates, so it is **private** and never goes into this repository.

**Yearly context (CELEC inland gauges / raw PARDIG, after QC):**

| Year | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Ratio | 1.42 | 1.25 | 1.44 | 1.38 | 1.42 | 1.36 | 1.47 | 1.35 | 1.57 | 1.24 | 1.26 |

INAMHI Guayaquil-area gauges: 1.18 (2023), 1.43 (2024), 1.15 (2025) and 1.08 (2026).
- `gauge_factor_check.py` gives the same series before QC.
- `wetseason_gauge_check.py` splits INAMHI into wet and dry seasons: Jan–May 1.21, Jun–Dec 1.28.

## 4. Elevation-band factor

These are the step factors from the wrf-verif `config.PARDIG_ADJ_BANDS`, fit to 164 INAMHI gauges from 6 to 25 October 2026:

| Elevation | ≤ 500 m | ≤ 1,500 m | ≤ 2,500 m | above |
|---|---|---|---|---|
| Factor | ×1.18 | ×1.21 | ×1.27 | ×1.74 |

- **Rounds before the PARDIG calibration:** forcing was built with these bands alone (`02_forcing/pardig_forcing.py`).
- **Inland shortfall:** the CELEC inland gauges still sit about 13 % above band-scaled PARDIG (1.36 / 1.18 ≈ 1.15). That is the reason for step 5.
- **Logistic factor:** `fit_logistic_factor.py` fits a continuous ×1.19 → ×2.0 version that the verification pages use. The PARDIG calibration does **not** use it.

## 5. Regional kernel factor (`regional_factor.py`)

The factor is built on the WRF-Hydro land grid (116 × 80, 3 km):

```
G(x) = exp( [Σ_i w_i(x) log r_wet,i + w0 log 1.18] / [Σ_i w_i(x) + w0] ),   w_i = exp(-d_i² / 2L²)
F(x) = G(x) × band(HGT_M(x)) / 1.18
```

- **Parameters:** L = 40 km and w0 = 0.1.
  - Far from gauges, G → 1.18, so F → the band factor.
  - Near gauges, F follows the gauges and keeps the elevation shape.
- **Range of F:** 1.12 to 2.21.
- **Where F changes most:** F/band is about 1.2 in the northeast (Baba and the upper Daule foothills), 0.95–1.0 on the coast and around Guayaquil, and about 1.05 in the south.
- **Figure:** `results/fig_pardig_factor.png`.

**Leave-one-out check:** each station is left out of the kernel in turn, and gauge/model is computed at that station.
The table shows the median per group.

| Group | Before (band only) | After (regional factor) |
|---|---|---|
| Baba (CELEC) | 1.25 | 1.08 |
| Daule-Peripa (CELEC) | 1.06 | 0.96 |
| INAMHI Guayaquil area | 0.98 | 1.00 |

```bash
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I regional_factor.py OUT_DIR   # login node, ~2 min
```

**Reconstruction note.** The live `pardig_factor.npz` (2026-11-29 13:10) was made interactively, and no script was saved.
`regional_factor.py` rebuilds it from the documented method. Its station ratios match exactly.
- **Field:** median F ratio 1.0008, 99th-percentile difference 2.9 %, maximum 0.067 at one high cell.
- **Leave-one-out:** 1.077 / 0.956 / 0.996, against the live 1.083 / 0.964 / 0.996.

The archived field in `results/pardig_factor.npz` is the one the forcing used. Treat it as authoritative.

**Check:** `pardig_factor.json` has L_km 40, w0 0.1, and leave-one-out values near 1.

## 5b. Smooth elevation shape: logistic with a ×2.2 ceiling (2026-11-30, in use from here on)

**Why.** The regional factor of section 5 multiplies the regional station field by the *step* elevation bands, so it jumps
from ×1.27 to ×1.74 at 2,500 m (a 37 % step at one contour). It should follow the logistic curve of `fit_logistic_factor.py`.
Multiplying the regional field by the logistic as-is pushed the highlands to ×2.4–2.5, because the lowland station
adjustment (fit to gauges below about 2,200 m) stacked on the highland factor.

**Highland check (`highland_check.py`).** All INAMHI hourly gauges, 11 Sep – 27 Oct 2026; no wet-season (Jan–May) hourly
data exist in the archive. Gauge/PARDIG at 3,500–4,000 m: 2.54 for all gauges, but 2.05–2.23 for gauges or days with
meaningful PARDIG totals (≥ 25 mm per gauge, or ≥ 1 mm per day); the higher values come from small totals (light rain
PARDIG misses). On days with PARDIG > 10 mm the ratio above 3,000 m is 1.31. Nearly all highland gauges are near Quito.
Steve chose a **×2.2 ceiling** (2026-11-30). Recheck when wet-season hourly data arrive.

**The factor (`make_factor_logistic22.py` → `pardig_factor_logistic22.npz`):**
```
F(cell) = L(z) × (1 + w(z) × (rel − 1))
L(z)    = 1.19 + (2.2 − 1.19) / (1 + exp(−(z − 2845) / 229))       logistic, ceiling ×2.2
rel     = (section-5 factor) / (step band)                           the regional station adjustment (1 = coast prior)
w(z)    = 1 below 1,500 m, cosine taper to 0 at 3,000 m and above
```
Range ×1.13–2.20; domain mean ×1.418 (section-5 factor ×1.407). Lowlands unchanged except lo 1.19 vs 1.18 (+0.8 %).

![factor vs elevation](logistic_factor_22.png)
![factor map](pardig_factor_22_map.png)
![highland check](highland_logistic_wet.png)

## 6. Justification figure

`results/fig_pardig_justification.png` has three panels:
- **(a)** Gauge/PARDIG ratio against elevation at the 164 INAMHI gauges, with the step bands and the logistic fit.
- **(b)** The yearly CELEC and INAMHI ratios above. The deficit holds every year from 2016 to 2026.
- **(c)** The effect on hydrology. With CHIRPS (round 1), La Capilla KGE was 0.23 and the volume 1.46× too high. With gauge-scaled PARDIG (round 2), KGE was 0.82 and the volume 0.95, against WRF-RRI Hydro's 0.66.

No script was saved for this figure. All of its numbers come from parts 2–4 and from the
procedure document, "WRF-Hydro for Guayas: implementation procedure", section 4.

## Hard-coded paths

`/data/elnino-ec/a/snesbitt/pardig_hist`, `.../wrf_verif/celec/{daily,stations}.parquet`, `.../wrfhydro/calib2/pardig2026`,
`.../wrfhydro/domain/geo_em.guayas.nc`, `/data/accp/a/snesbitt/gauge-ec/meta/stations_current.parquet`, and the env
pythons under `/data/NASA/a/snesbitt/mambaforge/envs`. See [paths.md](../../paths.md).
