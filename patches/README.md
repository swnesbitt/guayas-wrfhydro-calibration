# Patches

| File | Applies to | What |
|---|---|---|
| `wrf_hydro_nwm_public-v5.4.0.patch` | `NCAR/wrf_hydro_nwm_public` v5.4.0 (commit `49b0fba`) | `module_levelpool.F90`: calls `rule_reservoir_step` instead of `LEVELPOOL_PHYSICS` when the rule file names the lake. Also adds the new module to `CMakeLists.txt` and the `Makefile`. |
| `module_rule_reservoir.F90` | new file, `src/Routing/Reservoirs/Level_Pool/` | WRF-RRI Hydro's flood_v3 rule for Daule-Peripa. It covers the Baba transfer climatology, ET0 evaporation, the spill and the storage cap. It also reads the optional start keys `init_storage_m3`, `init_hist` and `et0_days`. See step 05. |
| `module_rule_reservoir_rri4.patch` | `module_rule_reservoir.F90` above | The rri4 build only (source copy `src_rri4`, step 14): flood_v4 keys `target_level`, `level_response`, `level_response_monthly` and the optional `level_response_below` (one-sided response). The keys are parsed robustly, and garbled lines are logged and ignored. Without the keys, the output is byte-identical to the module above. Apply it with `patch` after copying the module (command below). |
| `wrf_hydro_gis_preprocessor.patch` | `NCAR/wrf_hydro_gis_preprocessor` (commit `fb48c11`) | `numpy.in1d` → `isin`. Fixes the SRS of the lake/RouteLink spatial join, which otherwise finds 0 lakes. Initializes `trans`. Sets `landClass = "MODIS"`. Needed for step 04. |

To apply them:

```bash
cd wrf_hydro_nwm_public && git checkout v5.4.0 && git apply ../patches/wrf_hydro_nwm_public-v5.4.0.patch
cp ../patches/module_rule_reservoir.F90 src/Routing/Reservoirs/Level_Pool/
# rri4 only (step 14): (cd src/Routing/Reservoirs/Level_Pool && patch module_rule_reservoir.F90 < ../../../../../patches/module_rule_reservoir_rri4.patch)
cd ../wrf_hydro_gis_preprocessor && git checkout fb48c11 && git apply ../patches/wrf_hydro_gis_preprocessor.patch
```

These are `git diff` exports of the live trees on keeling (`/data/elnino-ec/a/snesbitt/wrfhydro/src/`). `sync.sh` regenerates them.
