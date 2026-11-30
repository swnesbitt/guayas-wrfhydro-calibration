# Hard-coded keeling paths and what to change

The scripts keep the paths they ran with, so that they stay identical to the live copies. To run them elsewhere, set
up the same layout under a new root, or search and replace the prefixes below.

```bash
grep -rnE "/data/(elnino-ec|keeling|NASA|gpm|accp)/" steps/ tools/ sync.sh
```

## Roots

The PARDIG calibration lives in `wrfhydro/calib5` and the RRI calibration in `wrfhydro/calib6` on keeling.

| Keeling path | What it is | Change to |
|---|---|---|
| `/data/elnino-ec/a/snesbitt/wrfhydro` (`W=`, `H=`, `C5=`, `C=`) | the WRF-Hydro working tree: `domain/`, `forcing/`, `build/`, `src/`, `runs/`, `calib*/`, `logs/` | your work root |
| `/data/elnino-ec/a/snesbitt/pardig_hist` | PARDIG 2016–2025 zarr, gauge QC, INAMHI email data (private) | your data root |
| `/data/elnino-ec/a/snesbitt/rri/hindcast/era5l` | ERA5-Land monthly files (`era5land_YYYYMM.nc`) | wherever you download ERA5-Land |
| `/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv` | CELEC daily reservoir and river data (**private**) | the copy you receive from the PI |
| `/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/topo_500m` | WRF-RRI Hydro's HydroSHEDS-conditioned rivers (acc, dem) | a copy from the PI, or HydroSHEDS 15″ |
| `/data/elnino-ec/a/snesbitt/wrf_verif/celec/{daily,stations}.parquet` | CELEC rain gauges (**private**) | the copy you receive from the PI |
| `/data/accp/a/snesbitt/gauge-ec/meta/stations_current.parquet` | INAMHI station elevations (`wetseason_gauge_check.py` only) | from the PI |
| `/data/elnino-ec/a/snesbitt/wrf_ec2/domains/fast_test/geo_em.d02.nc` | WRF d02 geogrid output that the land grid is cut from | your WPS geogrid d02 |
| `/data/elnino-ec/a/snesbitt/wrf_ec2/fcsts/` | WRF GFS-ARG forecasts (2026-11 meteorology in `bridge_forcing.py`) | not needed for 2016–2025 |
| `/data/elnino-ec/a/snesbitt/wrf_verif/grid/imerg_hr`, `grid_scores.json` | IMERG for the bridge rain (later overwritten by PARDIG) | not needed |
| `/data/elnino-ec/a/snesbitt/tablero_guayas/data/static/geo.json` | province and canton outlines (maps) | any outline file |
| `/data/elnino-ec/a/snesbitt/wrf_datos/data/*/rri/rri.json` | WRF-RRI Hydro forecast-point list (`make_points_lakes.py`) | a CSV of points (FID, LAT, LON, NAME) |
| `/data/accp/a/snesbitt/WPS_GEOG/topo_gmted2010_30s` | GMTED2010 (domain planning) | your WPS_GEOG |
| `/data/gpm/a/snesbitt/{chirps-v3-nwsa,pdirnow-nwsa}.zarr` | CHIRPS and PDIR rain in `spinup_forcing.py` (rain later replaced) | not needed if you build met in `era5` mode |
| `/data/keeling/a/snesbitt/python/wrf-verif` | verification package (`fit_logistic_factor.py` only) | not needed for the PARDIG calibration |

## Software

| Keeling path | What | Change to |
|---|---|---|
| `/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python` | analysis env (`envs/py3.yml`) | `python` from your env |
| `/data/NASA/a/snesbitt/mambaforge/envs/icechunk/bin/python` | PARDIG download env (`envs/icechunk.yml`) | same |
| `/data/NASA/a/snesbitt/mambaforge/etc/profile.d/conda.sh` + `conda activate wrfh_gis` | GIS env (`envs/wrfh_gis.yml`) | your conda |
| `/data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh` (`ec2_load_modules`, `ec2_scrub_slurm_mem`) | Intel oneAPI, Intel MPI, HDF5 1.14.5, NetCDF 4.9.2 modules; unsets `SLURM_MEM_*` | your `module load` lines (see step 03) |
| `/data/elnino-ec/a/snesbitt/wrfhydro/build/v5.4.0-spatial-rri2/Run/wrf_hydro_NoahMP.exe` (`EXE=` in `make_run5.py`) | the executable | your build |
| `/data/elnino-ec/a/snesbitt/wrfhydro/src/wrf_hydro_gis_preprocessor` | patched preprocessor | your clone + patch |

## Slurm settings to revisit

- **`#SBATCH -p node -A snesbitt-group --constraint=h20`:** the keeling partition, account and node type (20 cores, 256 GB).
- **`#SBATCH -o /data/elnino-ec/.../logs/...`:** log paths. The directories must exist before you submit.
- **`dds5.py`:**
  - `PROD` (production job names) and `production_pending()` are keeling-specific courtesy gates. Elsewhere, make it `return False`.
  - `squeue -u snesbitt`: change the user.
