# Step 06: Cold start matched to WRF-RRI Hydro

**Purpose:** both calibrations start every season the way Deffi Putri's WRF-RRI Hydro starts its 2017 case
(`RRI_2017_case/config.json`, `reservoir_v2`) and its hindcast (`rri/hindcast/code/ops_run_hc.py`). The point is that
calibrated parameters do not absorb a different initial state, and the two models can be compared like for like.

| Item | WRF-RRI Hydro (reference) | WRF-Hydro (both calibrations) |
|---|---|---|
| Start date | 1 October (2016-10-01 for the 2017 case) | 1 October of year Y−1, 01Z, every season |
| Soils | dry | SMOIS = wilting point (`soil_properties.nc` smcwlt), per cell and per layer, on 8,267 soil cells; SH2O = SMOIS (HRLDAS cold start) |
| Groundwater | n/a (RRI has no GW bucket) | model default, Zinit = 0.2 Zmax |
| Reservoir storage | S = S0_clim = 1,830,838,667 m³ (useful storage) | `init_storage_m3 1830838667` in the rule file → level 79.48 m |
| 7-day inflow window | empty | empty (no `init_hist`) |
| Reservoir rule | flood_v3 + Baba transfer climatology + ET0 evaporation | same, ported (step 05) |
| Upper Daule | separate upstream model → daily natural inflow to the dam | parameter zone "upper" (step 07), scored on CELEC natural inflow |
| Lower Daule | main model, release as boundary; scored at La Capilla and Vinces | parameter zone "lower" (step 07), scored at La Capilla (no Vinces data on keeling) |
| Score window | 1 Jan – 31 May | 1 Jan – 31 May of each season |

The RRI settings come from `config.json`:
- `reservoir_v2`: `S0_clim_m3` 1830838667, `C_useful_m3` 3.26e9, `VCOEF`, `k_evap` 1.05, `baba_clim`;
- `period`: start 2016-10-01, eval_start 2017-01-01, end 2017-05-31.

## Scripts

**`make_base_domain.py`** builds `domains/base_dry` (in the PARDIG calibration folder) from `domain/DOMAIN`. It hard-links every file except
`wrfinput.nc`, which it copies and dries. The parameters stay uncalibrated:

| Parameter | Default |
|---|---|
| refkdt | 3 |
| slope | 0.1 |
| soil and routing factors | 1 |
| LKSATFAC | 1000 |
| GW bucket | Zmax 50 mm, Zinit 10 mm, Expon 3, Coeff 1 |
| Route_Link Manning n | as built |

The script also writes `dry_start.json`:

| Layer | SMOIS before (uniform) | after: mean | after: range |
|---|---|---|---|
| 1 | 0.20 | 0.0946 | 0.047–0.138 |
| 2 | 0.21 | 0.0946 | 0.047–0.138 |
| 3 | 0.25 | 0.0946 | 0.047–0.138 |
| 4 | 0.27 | 0.0946 | 0.047–0.138 |

```bash
cd /data/elnino-ec/a/snesbitt/wrfhydro/calib5
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I make_base_domain.py     # seconds, login node
```

**`make_run5.py`** builds one season's run directory: `make_run5.py RUN_DIR START END DOMAIN_DIR FORCING_DIRS`.
- It links the `v5.4.0-spatial-rri2` executable and the domain.
- It symlinks the forcing hours (the first directory that has an hour wins).
- It copies the TBLs and edits the cold namelists from `runs/spinup_2025090200` (see step 03).
- It writes `reservoir_rule.txt` with `start_date` = the model start, `init_level -1` and `init_storage_m3 1830838667`.
- It asserts that the file has no `init_hist`.

`run_season5.sh` (step 08) calls it, so you do not normally run it by hand.

## Checks

The first-hour start state goes into every season's `score.json` (see `results/calib5_start_check.json`):

| Quantity | Value |
|---|---|
| `rule_log_initial_storage_m3` | 1830838667 |
| `level_m` at the first LAKEOUT (2016-10-01 02Z) | 79.478 |
| `storage_from_level_m3` | 1.830247e9 (differs by 0.03 % from the rule's storage; see step 05) |
| `ldasout_soil_m_land_mean` (first LDASOUT, all 4 layers) | 0.0946 = `wrfinput_smois_land_mean` |

If the first LDASOUT soil moisture does not equal the wrfinput SMOIS, the run did not cold start from the dried
wrfinput. Look for a `RESTART_FILENAME_REQUESTED` left in the namelist.

## Hard-coded paths

- `W=/data/elnino-ec/a/snesbitt/wrfhydro`.
- The template run `runs/spinup_2025090200`.
- The executable `build/v5.4.0-spatial-rri2/Run/wrf_hydro_NoahMP.exe`.
- The rule template `calib/rule/reservoir_rule.txt` (the same file as `../05_reservoir_rule/reservoir_rule.txt`).
