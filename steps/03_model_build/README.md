# Step 03: Build WRF-Hydro v5.4.0 with the Guayas patches (`v5.4.0-spatial-rri2`)

**Purpose:** this step compiles the standalone (offline) WRF-Hydro executable that both calibrations use. It is NCAR v5.4.0 with
SPATIAL_SOIL, plus one new module, the WRF-RRI Hydro rule reservoir for Daule-Peripa (step 05).

## Inputs

- **NCAR WRF-Hydro:** `https://github.com/NCAR/wrf_hydro_nwm_public`, tag **v5.4.0**. The tree we patched is at commit `49b0fba`.
- **Patches:** `../../patches/wrf_hydro_nwm_public-v5.4.0.patch`, which hooks the module into the level pool and adds it to CMake and the Makefile.
- **New module:** `../../patches/module_rule_reservoir.F90`, which goes in `src/Routing/Reservoirs/Level_Pool/`.
- **Toolchain on keeling:** `config_ec2.sh` → `ec2_load_modules`, the same as WRF 4.7.1:
  ```
  module load intel/intel-tbb intel/intel-compiler-rt intel/intel-umf intel/intel-oneapi intel/intel-mpi \
              intel/hdf5-1.14.5-intel-oneapi intel/netcdf4-4.9.2-intel-oneapi
  FC=mpiifx CC=mpiicx   (falls back to mpiifort/mpiicc)
  ```
  Any MPI Fortran compiler with NetCDF-Fortran should work. The calibration results were made with Intel oneAPI on
  keeling h20 nodes, so expect small numerical differences elsewhere.

## Commands

```bash
git clone https://github.com/NCAR/wrf_hydro_nwm_public.git && cd wrf_hydro_nwm_public && git checkout v5.4.0
git apply /path/to/repo/patches/wrf_hydro_nwm_public-v5.4.0.patch
cp /path/to/repo/patches/module_rule_reservoir.F90 src/Routing/Reservoirs/Level_Pool/
# edit B= and the cmake source path in build_rri2.sh, then
sbatch build_rri2.sh        # node partition, h20, 16 tasks, 32 GB, 1 h limit; ~1 min (job 1239027: 48 s)
```

`build_rri2.sh` runs:
```
cmake <src> -DSPATIAL_SOIL=1 -DWRF_HYDRO=1 -DNetCDF_ROOT=$NETCDF -DCMAKE_BUILD_TYPE=Release && make -j 16
```
`build.sh` is the same build without the patch (`v5.4.0-spatial`). It is kept for reference.

## Output and checks

- The executable is `build/v5.4.0-spatial-rri2/Run/wrf_hydro_NoahMP.exe`. `make_run5.py` (step 06) symlinks it into each run as `wrf_hydro.exe`.
- **Check 1:** `nm`/`strings` on the executable shows `rule_reservoir`.
- **Check 2:** a run with `reservoir_rule.txt` in the run directory logs the rule's initial storage line. With the shared cold start (step 06) it reads `1830838667` m³; see `results/calib5_start_check.json`.
- **Check 3 (regression):** without a rule file, the output is the stock level pool.

## Run templates (`run_templates/`)

`make_run5.py` copies these from `runs/spinup_2025090200` and edits a handful of keys for each season:
- `namelist.hrldas.cold` and `hydro.namelist.cold`;
- `CHANPARM.TBL`, `GENPARM.TBL`, `HYDRO.TBL`, `MPTABLE.TBL` and `SOILPARM.TBL`.

| Setting | Value |
|---|---|
| Noah-MP | DYNAMIC_VEG 4, RUNOFF 3, RADIATIVE_TRANSFER 3, spatial soils (`SPATIAL_FILENAME = ./DOMAIN/soil_properties.nc`); 1 h land step, hourly forcing (`FORC_TYP = 1`) |
| Routing | 250 m (DXRT 250, AGGFACTRT 12); subsurface + overland on; reach-based Muskingum-Cunge (`channel_option 2`, `Route_Link.nc`); lakes on (`lake_option 1`) |
| Groundwater | bucket (`GWBUCKPARM.nc`, `GWBASINS.nc`) |
| Set by `make_run5.py` | DTRT_CH 300 s, DTRT_TER 30 s, CHRTOUT off, LAKEOUT on, frxst points on, daily LDASOUT, restart only at the end |

## Source provenance

[`PATCHES.txt`](PATCHES.txt) is the dated patch log from the live tree. It also records the GIS preprocessor patches
(`../../patches/wrf_hydro_gis_preprocessor.patch`, against `NCAR/wrf_hydro_gis_preprocessor` at commit `fb48c11`), which step 04 needs.

## Hard-coded paths

- `/data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh` (the module set).
- The build and source directories under `/data/elnino-ec/a/snesbitt/wrfhydro/`.
- The log path in the `#SBATCH -o` line.
