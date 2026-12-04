# WRF-Hydro calibration for the Guayas basin (Ecuador)

This repository documents the calibration of an offline WRF-Hydro v5.4.0 model of the Guayas basin and the rest of
Guayas province, step by step, so that a graduate student can reproduce it. Two calibrations are run and compared
(see *Two calibrations* below):

- **The RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was):** Jan–May 2002 and 2003, against GRDC
  La Capilla and Vinces, with Deffi Putri's IMERG rain corrected with CHIRPS.
- **The PARDIG calibration:** Jan–May 2019, 2021, 2023 and 2025, on gauge-corrected regional PARDIG, upper zone then
  lower zone.

Both rest on the same groundwork:

1. **The rain is fixed first.** PARDIG-NRT satellite rain is corrected with a regional, gauge-based factor (step 01).
2. **The model starts from scratch, set up like WRF-RRI Hydro.** WRF-Hydro is initialized the same way as Deffi
   Putri's WRF-RRI Hydro, the reference flood model for the basin:
   - a dry cold start on 1 October;
   - the Daule-Peripa reservoir at its climatological storage, run with the same flood_v3 release rule;
   - the upper Daule (natural inflow to the dam) and the lower Daule (dam → La Capilla) as separate zones;
   - the same La Capilla validation case (the 2017 season, including the 30 Nov 2016 – 30 May 2017 window);
   - independent validation on 2018–2025 and a 2026 test.

| Document | Contents |
|---|---|
| [PLAN.md](PLAN.md) | the plan for both calibrations and the reasoning behind it, with open questions |
| [PROGRESS.md](PROGRESS.md) | dated log with numbers, newest first. **Current status is at the top** |
| [DATA.md](DATA.md) | every input: source, period, how to get it, license. Private-data rules |
| [steps/](steps/) | 15 numbered steps, each a folder with a README (purpose, inputs, commands, Slurm resources, runtime, outputs, checks) and its scripts |
| [patches/](patches/) | the WRF-Hydro and GIS preprocessor patches and the new rule-reservoir module |
| [results/](results/) | scores, observed vs simulated hydrograph plots (`results/hydrographs/`), the PARDIG factor and figures |
| [paths.md](paths.md) | every hard-coded keeling path and what to change it to |
| [UPDATE.md](UPDATE.md), [sync.sh](sync.sh) | how to refresh this repository from the live tree |
| [envs/](envs/) | conda environment exports |

## Background (one paragraph)

The model was built on 2026-11-27 so that streamflow is forecast on every reach of the province, as a second model
beside WRF-RRI Hydro. Four earlier rounds taught three lessons:
- The rain input mattered more than the parameters. CHIRPS made the model 40–60 % too wet, and gauge-scaled PARDIG fixed most of that.
- The reservoir and the reach below the dam need their own targets, because compensating errors hide there.
- One-season calibrations can over-fit, so independent validation seasons matter.

Both calibrations restart from the uncalibrated domain with those lessons built in. Operations keep the parameters now
in operations (round 5) until a new set is validated.

## Two calibrations

Two WRF-Hydro calibrations are run on the same model, domain, reservoir rule and cold start, and compared with each
other and with WRF-RRI Hydro (Steve Nesbitt, 2026-11-30: *"do 1 and 2 and compare"*).

| | **RRI calibration (as Deffi's WRF-RRI Hydro)** | **PARDIG calibration** |
|---|---|---|
| Calibration seasons | Jan–May 2002 and 2003 | Jan–May 2019, 2021, 2023, 2025 |
| Rain | Deffi's IMERG corrected with CHIRPS | gauge-corrected regional PARDIG (steps 01–02) |
| Targets | GRDC La Capilla and Vinces | CELEC natural inflow (stage 1, upper zone), then La Capilla (stage 2, lower zone) |
| Parameters | 10 multipliers, whole domain | 10 multipliers per zone, upper then lower |
| Validation | 2017 (WRF-RRI Hydro's validation case) | 2017, plus 2018, 2020, 2022, 2024; test 2026 |
| Status | running (DDS iteration 9 of 10) | stage 1 done; stage 2 starting |

## Steps

**Shared setup**

| Step | Folder | What it produces | Time |
|---|---|---|---|
| 01 | [`01_pardig_gauge_correction`](steps/01_pardig_gauge_correction/) | PARDIG history, gauge QC, station ratios, **regional factor** `pardig_factor.npz` | hours (download) + minutes |
| 02 | [`02_forcing`](steps/02_forcing/) | hourly LDASIN 2016–2026 with ERA5-Land met and gauge-scaled PARDIG rain, rescaled to the regional factor (`pardigreg_*`) | ~3 h of Slurm |
| 03 | [`03_model_build`](steps/03_model_build/) | `wrf_hydro_NoahMP.exe` (v5.4.0 + rule reservoir), build `v5.4.0-spatial-rri2` | 1 min |
| 04 | [`04_domain`](steps/04_domain/) | `domain/DOMAIN`: 3 km land grid, 250 m routing, Route_Link, Daule-Peripa lake, spatial soils | an afternoon, login node |
| 05 | [`05_reservoir_rule`](steps/05_reservoir_rule/) | the flood_v3 + Baba rule, with its regression check against RRI | seconds |
| 06 | [`06_cold_start`](steps/06_cold_start/) | `domains/base_dry`: soils at the wilting point; reservoir at S0_clim 1.83 × 10⁹ m³; empty inflow window | seconds |
| 07 | [`07_zones`](steps/07_zones/) | upper-Daule zone (4,188 km²) and the lower zone (dam → La Capilla) | minutes |

**PARDIG calibration**

| Step | Folder | What it produces | Time |
|---|---|---|---|
| 08 | [`08_pardig_seasons_and_scoring`](steps/08_pardig_seasons_and_scoring/) | `years5.json` (calibrate 2019/21/23/25; validate 2017 + 2018/20/22/24; test 2026), `score5.py`, `run_season5.sh` | n/a |
| 09 | [`09_pardig_smoke_test`](steps/09_pardig_smoke_test/) | 2017 season, defaults: KGE 0.566, objective 0.504 | 36 min |
| 10 | [`10_pardig_stage1_upper`](steps/10_pardig_stage1_upper/) | DDS in the upper zone on natural inflow; 10 rounds × 3 candidates × 4 seasons (**done**, objective 0.242) | ~9 h |
| 11 | [`11_pardig_stage2_lower`](steps/11_pardig_stage2_lower/) | DDS in the lower zone on La Capilla, same seasons (**starting**: smoke season running) | ~10 h |

**RRI calibration**

| Step | Folder | What it produces | Time |
|---|---|---|---|
| 12 | [`12_rri_calibration`](steps/12_rri_calibration/) | forcing Oct 2001 – May 2003 with Deffi's rain, Vinces output point, smoke test, DDS on GRDC La Capilla + Vinces (**running**) | ~11 h |

**Comparison**

| Step | Folder | What it produces | Time |
|---|---|---|---|
| 13 | [`13_comparison`](steps/13_comparison/) | RRI calibration vs PARDIG calibration vs WRF-RRI Hydro vs round 5 (in operations) on 2017, 2002–2003, 2018–2024 and 2026 (**validation done; round 5 + v4cap best, 2026-12-04**) | ~1–2 h |

**The Daule-Peripa release rule**

| Step | Folder | What it produces | Time |
|---|---|---|---|
| 14 | [`14_dam_rule_refit`](steps/14_dam_rule_refit/) | flood_v4 refit of the release rule to CELEC 2013–2026, the rri4 build, coupled validation, and the capped, one-sided variant `v4cap` that passes the bar (**done; in operations with round 5 since 2026-12-04**) | ~1 h per coupled set |

**The configuration in operations (round 5 + v4cap)**

| Step | Folder | What it produces | Time |
|---|---|---|---|
| 15 | [`15_r5v4cap_runs`](steps/15_r5v4cap_runs/) | round 5 + v4cap analysis from 1 Oct 2026 (for the RRI coupling) and a continuous 2016 → now river reanalysis for percentiles and return levels (**analysis done; reanalysis set up, not started**) | ~1 h; reanalysis one job (≤ 4 h limit) per year segment |

**From a clean machine:**
1. Create the conda envs (`envs/`).
2. Request the private gauge and CELEC data (DATA.md).
3. Download PARDIG, ERA5-Land and GLO-30 (step 01, step 02 and DATA.md).
4. Build WRF-Hydro with the patches (step 03).
5. Build the domain (step 04).
6. Run the shared steps 01 → 07, then each calibration's steps, then step 13. Each step's README says what to check before moving on.

The scripts keep the keeling paths they ran with. Edit them using [paths.md](paths.md).

## Software and versions

| Component | Version |
|---|---|
| WRF-Hydro | NCAR `wrf_hydro_nwm_public` **v5.4.0** (commit `49b0fba`), standalone, `SPATIAL_SOIL=1`, `WRF_HYDRO=1`, CMake Release, **plus** `patches/` → build `v5.4.0-spatial-rri2` |
| GIS preprocessor | NCAR `wrf_hydro_gis_preprocessor` commit `fb48c11` + `patches/wrf_hydro_gis_preprocessor.patch` (WhiteboxTools from the env) |
| Compilers / MPI / I/O | Intel oneAPI (`mpiifx`/`mpiicx`), Intel MPI, HDF5 1.14.5, NetCDF 4.9.2 (keeling modules `intel/intel-oneapi intel/intel-mpi intel/hdf5-1.14.5-intel-oneapi intel/netcdf4-4.9.2-intel-oneapi`) |
| Python, analysis (`envs/py3.yml`) | Python 3.11, numpy 1.26, pandas 2.3, xarray 2026.2, netCDF4 1.6, scipy 1.10, zarr 3.1, matplotlib |
| Python, data fetch (`envs/icechunk.yml`) | Python 3.13, zarr 3.1, numcodecs, requests (PARDIG download) |
| Python, GIS (`envs/wrfh_gis.yml`) | numpy 1.26 (pinned), GDAL with libgdal-netcdf, f90nml, whitebox |

Always run Python with `PYTHONNOUSERSITE=1` and `-I`. On keeling, packages in the user site shadow the env's own zarr
and netCDF4.

## Hardware used

- **Cluster:** keeling, University of Illinois, Slurm. Partition `node`, account `snesbitt-group`, constraint `h20`:
  20-core, 256 GB nodes.
- **Season job:** a full-domain season (8 months, hourly forcing, 250 m routing) is one Slurm job with 1 node,
  20 MPI ranks and 48 GB. It runs in **34–41 min**.
- **DDS round:** 8 single-season jobs, about 40 min.
- **Login node:** the DDS driver, the GIS preprocessor and small scripts.
- **Partition rule:** never use the `elnino-ec` partition. It runs the operational forecasts.
- **Other runtimes:** the forcing rescale took 2 h 49 min (16 cores); the WRF-Hydro build takes about 1 min (16 cores).

## People

- **PI:** Steve Nesbitt, University of Illinois.
- **WRF-RRI Hydro reference model and configuration:** Deffi Putri. Her code is not copied here; only her settings are described.
- **Data partners:** Prefectura del Guayas, CELEC EP and INAMHI.

Observation data stay on keeling; the repository holds only plots of them (DATA.md).
