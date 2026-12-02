# Step 14: Refit of the Daule-Peripa release rule (flood_v4 and `v4cap`, 2026-12-01)

**Purpose:** validation (step 13) showed that the Daule-Peripa release rule, not the watershed parameters, limits
La Capilla skill. This step refits the rule to CELEC 2013–2026, checks the refit inside WRF-Hydro, and screens a capped,
one-sided variant that passes the promotion bar. Live folder: `calib5/dam_refit/`. Nothing here is installed in
operations.

## Scripts

| Script | What |
|---|---|
| `core.py` | Shared loaders (CELEC daily series, read in place on keeling), KGE and the season scores. |
| `rule_mirror.py` | Numba mirror of `module_rule_reservoir.F90` (flood_v3 and flood_v4). Matches the Fortran to 2 × 10⁻⁴ m³/s. |
| `diagnose.py` | Diagnosis of the current rule: seasonal vs day-to-day errors. |
| `fit.py`, `fit_ksweep.py` (+ `fit_job.sh`, `ksweep_job.sh`, `ksplit_job.sh`) | Differential-evolution fits, leave-one-year-out over 14 water years. |
| `evaluate.py`, `capilla.py`, `figures.py` | Held-out scores, and the La Capilla estimate obtained by routing a new release onto existing runs (lag kernel). |
| `verify_mirror.py`, `verify_rri4.py`, `verify_asym.py` | Mirror against the compiled module (standalone test driver from step 05). |
| `run_season5d.sh` | One coupled season on build rri4 with a given rule file. Fails with rc 96/97 if the v4 keys are not logged. Keeps `lake_hourly.csv`. |
| `extract_lake.py` | Hourly lake inflow/outflow/level from LAKEOUT. |
| `coupled_reservoir.py` | Reservoir skill of the coupled runs vs CELEC, the mirror consistency check and `fig_coupled_level.png`. |
| `asym.py`, `screen.py`, `screen_grid.py`, `fit_cap.py` (+ `fitcap_job.sh`) | Asymmetric (one-sided) mirror and the offline capped-ceiling screen, anchored on the coupled k20 runs. |

Rule files: `reservoir_rule_refit.txt` (flood_v4, k = 20), `reservoir_rule_refit_k142.txt`, and
`reservoir_rule_refit_cap.txt` (**`v4cap`**: the k20 parameters with rmax 410 m³/s, `level_response 50`,
`level_response_below 0`).

Build: `steps/03_model_build/build_rri4.sh` compiles `v5.4.0-spatial-rri4` from a *copy* of the source tree
(`src_rri4`). Its only difference from the shared tree is `module_rule_reservoir.F90`; see
`patches/module_rule_reservoir_rri4.patch` and `steps/03_model_build/PATCHES_rri4.txt`. Without the v4 keys, rri4
reproduces rri2 byte for byte.

The coupled seasons are run through `steps/13_comparison/validation_dds3/validate.py` (sets `it010_0_k20`,
`it010_0_k142`, `it010_0_v4cap`) and scored with `analyze.py`.

## Not in this repository
The score tables (`*.csv`), the fits (`*.json`), `eval_series.pkl`, the write-ups `RESULTS.md`, `VALIDATION.md` and
`SCREEN.md`, and `fortran_check/` stay on keeling because they hold CELEC series or observed monthly means. The scores
are quoted in PROGRESS.md (2026-12-01 entries).
