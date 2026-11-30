# Step 02: Forcing (gauge-scaled PARDIG LDASIN, then the regional rescale)

**Purpose:** this step writes hourly WRF-Hydro forcing (`FORC_TYP=1`, one `YYYYMMDDHH.LDASIN_DOMAIN1` file per hour) on the
Guayas land grid for 2016-01 to 2026-11. Meteorology comes from ERA5-Land, and rain is PARDIG-NRT with the step-01 factor.
The work has two stages:

1. Build `forcing/pardig_{1617,1725,2026}` with the **elevation-band** factor (`pardig_forcing.py`). These
   directories were built for calib2–4 and are reused as they are.
2. Rescale the rain to the **regional** factor (`rescale_forcing.py`), giving `forcing/pardigreg_{1617,1725,2026}`.
   The PARDIG calibration uses only these.

## Inputs

| Input | Where (keeling) | Notes |
|---|---|---|
| PARDIG-NRT hourly | `pardig_hist/pardig_2016_2025_ec.zarr`, `wrfhydro/calib2/pardig2026/hourly.npz` | from step 01 |
| ERA5-Land hourly, 0.1° | `rri/hindcast/era5l/era5land_YYYYMM.nc` | t2m, d2m, sp, u10, v10, ssr, str (net radiation); downloaded for the RRI hindcast |
| Land grid | `wrfhydro/domain/geo_em.guayas.nc` | step 04 |
| Regional factor | `pardig_factor.npz` in the PARDIG calibration folder (= `results/pardig_factor.npz`) | step 01 |
| 2026 met after ERA5-Land | `wrfhydro/forcing/bridge` (WRF GFS-ARG chain, made by `bridge_forcing.py`) | only for 2026-11 |

## How the meteorology is made (`spinup_forcing.py` / `spinup_forcing_geo.py`)

ERA5-Land is interpolated bilinearly to the grid. The fields are:
- **T2D** = t2m; **PSFC** = sp; **U2D/V2D** = u10/v10.
- **Q2D** from d2m and sp, using Bolton's saturation vapor pressure.
- **SWDOWN** = net solar / (1 − albedo), with the albedo from geo_em ALBEDO12M of the month.
- **LWDOWN** = net thermal + 0.97σT2⁴.
- **Radiation timing:** ERA5-Land radiation accumulates from 00 UTC, so hourly fluxes are differences of the accumulations.

No lapse-rate correction is applied. `spinup_forcing_geo.py` is the same code with the grid taken from `WRFH_GEO`.

`era5l_rad_download.py` downloads ERA5-Land *downward* radiation (ssrd/strd) to replace the net-based approximation.
The download exists (`wrfhydro/era5l_rad/`), but **no PARDIG calibration forcing uses it yet**.

## How the rain is made (`pardig_forcing.py`)

- **Hourly rain:** PARDIG's hourly mean rate for the hour ending at T, interpolated bilinearly to the grid.
- **Scaling:** multiplied by the band factor of the cell's HGT_M (×1.18 / 1.21 / 1.27 / 1.74), then RAINRATE = mm/h ÷ 3600.
- **Gaps:** gaps of 3 h or less are filled linearly in time. Longer gaps are written as 0 and counted in the log.
- **Met source:** `era5` mode computes the meteorology from ERA5-Land. `DIR1,DIR2` mode copies an existing LDASIN file and replaces RAINRATE only.

## Commands (in order)

```bash
W=/data/elnino-ec/a/snesbitt/wrfhydro
# (a) 2016-01-01 09Z .. 2017-05-31 23Z; met copied from forcing/hind_1517 (ERA5-Land, made by spinup_forcing.py)
sbatch make_forcing_hist.sh        # its last line makes pardig_1617; the five sub-domain lines are calib2-only and can be removed
# (b) 2017-06-01 .. 2025-11-23 00Z, ERA5-Land met ("era5" mode), two jobs, 5 processes each
sbatch -J wrfh_frc_a make_forcing_1725.sh A
sbatch -J wrfh_frc_b make_forcing_1725.sh B
# (c) 2025-11-23 01Z .. 2026-11-27 00Z; met copied from forcing/spinup (ERA5-Land to 2026-08) and forcing/bridge
sbatch make_forcing_2026.sh        # its slice_forcing.py line is calib2-only
# (d) the regional rescale for the PARDIG calibration: rain_new = rain_old x F_regional / F_band, on copies
sbatch rescale_job.sh              # -> forcing/pardigreg_1617, pardigreg_1725, pardigreg_2026
```

**Making `forcing/hind_1517`.** The command was not saved. It was made with `spinup_forcing.py` for 2015-10 to 2017-05, and
only its non-rain fields are used. To rebuild it:
`WRFH_GEO=$W/domain/geo_em.guayas.nc python -s spinup_forcing.py 2015-10 2017-05 $W/forcing/hind_1517`.
That needs CHIRPS v3 and PDIR-Now for its own rain field, which is then overwritten. Alternatively, run (a) in `era5` mode.

**Making `forcing/spinup` and `forcing/bridge`.** These were built by `spinup_forcing.py 2024-09 2026-08` and
`bridge_forcing.py 2026-09-01T01 2026-11-27T00`. Only their meteorology is kept.

## Rebuild with the ×2.2 logistic factor (2026-11-30)

Same rescaling, new factor file (step 01, section 5b), new output folders; the old `pardigreg_*` stay.
```
sbatch rescale22_job.sh        # PARDIG_FACTOR=.../pardig_factor_logistic22.npz; rescale_forcing22.py -> forcing/pardigreg22_{1617,1725,2026}
```
Job 1243998 (node, 16 tasks, 5 h limit) wrote 2016–17 and most of 2017–25, then hit its time limit at 02:56Z on 30 Nov
(186 files short for 2017–25, 2026 not started). `rescale22_job.sh` now has an 8 h limit; the resubmission, job 1244724
(~11:00Z), resumes by skipping files already written and finished in 38 s with 12,399 / 74,329 / 8,880 files. Stage 1 of the PARDIG calibration (upper Daule, < 500 m) continues on `pardigreg_*`;
stage 2 and the validation runs use `pardigreg22_*`.

## Slurm resources and runtime

| Job | Partition / resources | Runtime |
|---|---|---|
| `make_forcing_hist.sh` | node, 1 task × 6 cpu, 40 GB, 4 h limit | 4 min in the recorded job 1238431 |
| `make_forcing_1725.sh A` / `B` | node, 1 task × 5 cpu, 40 GB, 12 h limit | 3–4 min each in the recorded jobs 1239964/5 |
| `make_forcing_2026.sh` | node, 1 task × 4 cpu, 24 GB, 2 h limit | 8 min (job 1238449) |
| `rescale_job.sh` | node, 16 tasks, 32 GB, 4 h limit | **2 h 49 min** (job 1242802) |

These wall times are from sacct. The grid is small (116 × 80), so each process writes about 40 files a second.
`rescale_job.sh` is slower because it copies each file before rewriting it. If the filer is slow, keep the 12 h limit.

## Outputs and checks

| Directory | Hours | Files | Size |
|---|---|---|---|
| `forcing/pardigreg_1617` | 2016-01-01 09Z – 2017-05-31 23Z | 12,399 | ~2.5 GB |
| `forcing/pardigreg_1725` | 2017-06-01 00Z – 2025-11-23 00Z | 74,329 | 15 GB |
| `forcing/pardigreg_2026` | 2025-11-23 01Z – 2026-11-28 00Z | 8,880 | ~1.8 GB |

**Checks:**
- The rescale log (`calib5/logs/rescale-<job>.out`) prints `written of` equal to the file count, and the ratio F/band
  between 0.952 and 1.270.
- A file in a pardigreg directory has RAINRATE = (the same file in pardig) × F/band, and every other variable is identical.
- The pardig_*.log files of `pardig_forcing.py` count the hours longer than 3 h that were written as 0. These should be rare.

## Hard-coded paths

- `W=/data/elnino-ec/a/snesbitt/wrfhydro` in every script.
- The ERA5-Land folder `.../rri/hindcast/era5l`.
- CHIRPS and PDIR zarrs under `/data/gpm/a/snesbitt/`, used only by `spinup_forcing.py` rain.
- WRF and verif paths in `bridge_forcing.py`.
- The py3 python.

See [paths.md](../../paths.md).
