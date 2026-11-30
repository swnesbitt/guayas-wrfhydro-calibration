# Data used by the RRI calibration and the PARDIG calibration

## Private-data rules (read first)

- **CELEC EP and INAMHI data are private.** That covers:
  - CELEC daily reservoir inflow, release, level, La Capilla flow and the Baba transfer;
  - CELEC rain gauges;
  - INAMHI rain gauges.

  They were shared with the project through the **Prefectura del Guayas**. To obtain them, ask the PI (Steve Nesbitt),
  who will route the request through the Prefectura. Do not redistribute them.
- **This repository holds none of them, and must never hold any.** That rules out:
  - observed series, `daily.csv` files from `evals/`, CSV/parquet/xlsx of gauges or flows;
  - station tables with coordinates or totals, such as `station_ratios.csv` and `gauge_qc_report.json`;
  - plots of observed hydrographs.
- **What is allowed:** scores and aggregate statistics (KGE, r, bias ratios, group-median gauge/PARDIG ratios) and derived
  smooth fields such as `results/pardig_factor.npz`.
- `sync.sh` refuses to stage the usual private file types. Check `git status` before every commit anyway.

## Inputs

| Dataset | Used for (step) | Period used | Where on keeling | How to obtain | License |
|---|---|---|---|---|---|
| **PARDIG-NRT** (Google, experimental), 0.1°, 15 min | rain, raw, before the gauge factor (01, 02) | 2016-01 – 2026-11 | `pardig_hist/pardig_2016_2025_ec.zarr`; `wrfhydro/calib2/pardig2026/hourly.npz` | public bucket `gs://pardig_1/NRT/` (`zarr_rechunked_as_timeseries/2016_to_2025/` and `zarr/2026_to_present/`) over HTTPS, no account; scripts in step 01 | CC BY 4.0 (cite the PARDIG product) |
| **CELEC rain gauges** (daily, ~30 inland stations, upper Daule and Baba) | gauge QC, station ratios, regional factor (01) | 2016 – 2026 | `wrf_verif/celec/daily.parquet`, `stations.parquet` | **private**: PI / Prefectura del Guayas | private, no redistribution |
| **INAMHI rain gauges** (daily 07–07 local; 31 Guayaquil-area stations from the email of 27/11/2026; plus hourly INAMHI gauges for the October 2026 band fit) | gauge QC, station ratios (01); elevation bands (01, via wrf-verif) | 2023-01 – 2026-06; 6–25 Oct 2026 | `pardig_hist/inamhi_email/`; ec-gauges ledger | **private**: PI / Prefectura del Guayas | private, no redistribution |
| **ERA5-Land** hourly, 0.1° (t2m, d2m, sp, u10, v10, ssr, str) | forcing meteorology (02) | 2015-10 – 2026-10 | `rri/hindcast/era5l/era5land_YYYYMM.nc` | Copernicus Climate Data Store, `reanalysis-era5-land` (`cdsapi`, free account; area about 0.8 to −3.4 N, −81.4 to −78.3 E) | Copernicus licence (free, attribution) |
| ERA5-Land downward radiation (ssrd, strd) | downloaded, **not yet used** (02) | 2000-05 – 2026-10 | `wrfhydro/era5l_rad/` | CDS; `steps/02_forcing/era5l_rad_download.py` | Copernicus licence |
| WRF GFS-ARG control chain (our own model) | forcing meteorology after ERA5-Land ends: 2026-11 only (02, test season) | 2026-11-01 – 2026-11-28 | `wrf_ec2/fcsts/*-WRF4.7.1-GFS-GUAYAS2-ARG` | project output, regenerable from GFS | project data |
| **Copernicus GLO-30 DEM** + water-body mask (WBM) | terrain, lakes, ocean mask (04) | static | `wrfhydro/domain/dem_cop30/{tiles,wbm}` | AWS Open Data `s3://copernicus-dem-30m/` (no account), or ESA PANDA | Copernicus DEM licence (free, attribution) |
| **HydroSHEDS** 15″ river network (as conditioned for WRF-RRI Hydro, `topo_500m`) | river burning, point snapping (04) | static | `rri/code/RRI_CUI/Project/Ecuador_test/topo_500m` | HydroSHEDS (hydrosheds.org) v1 15″; the conditioned grid comes from Deffi Putri's RRI setup (ask the PI) | HydroSHEDS licence (free, attribution) |
| **WRF geo_em.d02** (WPS 4.6 geogrid: MODIS IGBP land use, soil texture, ALBEDO12M, terrain) | land grid and land-surface fields (04) | static | `wrf_ec2/domains/fast_test/geo_em.d02.nc` → `wrfhydro/domain/geo_em.guayas.nc` | run WPS geogrid with the standard WPS_GEOG static data (UCAR) on the ensemble's d02 | public (UCAR/NCAR WPS static data) |
| GMTED2010 30″ | domain planning only (04) | static | `WPS_GEOG/topo_gmted2010_30s` | in WPS_GEOG | USGS, public domain |
| **CELEC daily reservoir and river data** (`daule_peripa_daily_celec.csv`): `inflow` (total), `transfer_from_baba`, release, `level_res`, `Q_lacapilla` | scoring: natural inflow = inflow − transfer_from_baba (08–12); level-pool first guess (04); rule regression (05) | 2013 – 2026-11-04 | `rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/` | **private**: PI / Prefectura del Guayas (CELEC EP) | private, no redistribution |
| WRF-RRI Hydro settings (reservoir v2, flood_v3 rule, S0_clim, Baba and ET0 climatologies; 2017 case) | rule port and cold start (05, 06) | n/a | `RRI_2017_case/config.json`, `RRI_forcing/DAM/release_rule_v3.json` | Deffi Putri / the PI | project, not redistributed here (only the numbers are quoted) |
| Province and canton outlines | maps only (04) | static | `tablero_guayas/data/static/geo.json` | project file | n/a |

**Rain products used only by earlier rounds** (CHIRPS v3, PDIR-Now, IMERG Late) are not inputs to the PARDIG calibration.
`forcing/hind_1517` contains CHIRPS × PDIR-Now rain, but the PARDIG calibration keeps only its meteorology. Its rain is replaced by PARDIG.

## Additional inputs for the RRI calibration

| Input | Use | Period | Where | License / access |
|---|---|---|---|---|
| GRDC daily discharge, La Capilla (3844400) and Vinces (3844450) | calibration targets | 1964/1970 – 2005 | Deffi's project on keeling, `observations/GRDC_5stations.zip` (originally INAMHI data) | GRDC data policy: request from the Global Runoff Data Centre; do not redistribute |
| IMERG corrected with CHIRPS (Deffi's RRI rain) | rain for 2001–2003 | Oct 2000 – 2003 (her files) | `RRI_CUI/Project/Ecuador_test/RRI_forcing/IMERG_RRI/rain_IMERGcorrCHIRPS_*.dat` | NASA GPM IMERG (open) and CHIRPS (CC BY 4.0); the corrected product is Deffi's |
| ERA5-Land hourly | temperature, humidity, wind, pressure, radiation | Oct 2001 – May 2003 | Copernicus CDS, as in step 02 | Copernicus licence |

No observations are copied into this repository; scripts read them in place.

## Products made here (and where they live)

| Product | Step | Location (keeling) | In this repo? |
|---|---|---|---|
| `gauge_qc_daily.parquet` (gauge + PARDIG pairs, flags) | 01 | `pardig_hist/` | no (private) |
| `station_ratios.csv` | 01 | PARDIG calibration folder (paths.md) | no (private) |
| `pardig_factor.npz/json` (regional factor field) | 01 | PARDIG calibration folder | **yes**, `results/` |
| LDASIN forcing `pardigreg_{1617,1725,2026}` (~19 GB) | 02 | `wrfhydro/forcing/` | no (regenerate) |
| `domain/DOMAIN`, `domains/base_dry` | 04, 06 | `wrfhydro/` and the PARDIG calibration folder | no (regenerate) |
| `zone_upper.npz` | 07 | PARDIG calibration folder | no (regenerate; `zone_upper.json` summary is in step 07) |
| per-season `score.json` | 08–10 | `evals/` in the PARDIG calibration folder | scores only, `results/calib5_scores.csv` |
