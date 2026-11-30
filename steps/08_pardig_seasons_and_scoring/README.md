# Step 08 (PARDIG calibration): Seasons and scoring

**Purpose:** this step fixes which wet seasons calibrate, validate and test the model, and how each season is scored.

## Seasons (`years5.json`, since 2026-11-30 02:30Z)

| Role | Seasons (scored year Y) | Run | Score window | Forcing |
|---|---|---|---|---|
| **Calibration** | 2019, 2021, 2023, 2025 | 1 Oct (Y−1) 01Z → 31 May Y 23Z | 1 Jan – 31 May | `pardigreg_1725` |
| Validation, WRF-RRI Hydro's season | 2017 | 1 Oct 2016 01Z → 31 May 2017 23Z | La Capilla 1 Jan – 31 May 2017 and 30 Nov 2016 – 30 May 2017; natural inflow | `pardigreg_1617` |
| Validation, other | 2018, 2020, 2022, 2024 | 1 Oct (Y−1) 01Z → 31 May Y 23Z | 1 Jan – 31 May | `pardigreg_1725` |
| Test | 2026 | 1 Oct 2025 01Z → 15 Nov 2026 23Z | 1 Jan – 4 Nov (end of CELEC data) | `pardigreg_1725,pardigreg_2026` |

**Why these seasons.** WRF-RRI Hydro was calibrated on January–May 2002 and 2003 (GRDC La Capilla and Vinces) and
validated on its 2017 case. PARDIG does not cover 2002–2003, so the PARDIG calibration uses other PARDIG wet seasons and keeps
2017 out of sample, so both models are compared on the same validation season. The RRI calibration (step 12) repeats the
2002–2003 calibration itself.

**Why cold starts.** Each season is an independent cold start (step 06), so no season carries a state calibrated in another,
and seasons can run in parallel.

*History: a five-season version (2017/19/21/23/25, 29–30 Nov) and a 2017-only version (30 Nov, iteration 0) were
stopped and archived in `archive_5season_20261130/` and `archive_2017only_20261130/` in the live folder.*

## Objective (`score5.py`, stage 1)

**Simulated.** LAKEOUT `inflow` of lake 1. This is QLAKEI, the routed channel inflow into the reservoir. The rule adds
the Baba transfer only inside its own water balance, so this is the model's **natural** inflow.

**Observed.** CELEC `daule_peripa_daily_celec.csv`: **natural inflow = `inflow` − `transfer_from_baba`**.
- CELEC's `inflow` column is the *total* inflow, Baba included.
- Deffi's RRI analysis (`analyze_2017.py`) and our earlier scoring subtract the transfer the same way.
- No score window has missing values.

**Daily means.** These are Ecuador local days (UTC−5), using complete 24-hour days only.

**Score per season.**
```
objective = (1 − KGE) + 0.3 · | V_sim / V_obs − 1 |
```
- KGE uses r, the bias β = μ_sim/μ_obs and the variability γ = σ_sim/σ_obs.
- V is the volume over the observed top 5 % of days. It is reported as `peak_ratio` in the scores.

**Evaluation objective.** The mean over the calibration seasons. Since 2026-11-30 02:30Z that is 2019, 2021, 2023 and 2025. A failed season scores 9.

**Start state.** `score.json` also records the start state (see step 06).

```bash
python score5.py SEASON_RUN_DIR YEAR     # -> score.json and daily.csv in the run dir (seconds)
```

**`daily.csv` contains observed CELEC flows. It is private: never copy it into this repository.**

## One season per Slurm job (`run_season5.sh`)

```bash
sbatch run_season5.sh EVAL_DIR YEAR      # EVAL_DIR/DOMAIN must exist (apply_zone5 output)
```

**Resources:** `node` partition, account snesbitt-group, `--constraint=h20`, 1 node, 20 MPI ranks, 48 GB, 3 h limit.

**Runtime:** 33–37 min for an 8-month season. For example, the 2017 smoke test took 2,131 s of model time and 36 min of job time.

**What the job does:**
1. Loads the Intel modules.
2. Clears the leaked `SLURM_MEM_*` variables.
3. Runs `make_run5.py` and turns CHANOBS off.
4. Runs `mpirun -np 20 ./wrf_hydro.exe`.
5. Runs `score5.py`.
6. Writes `status` (`done` or `FAIL …`).
7. Deletes the bulky outputs: CHRTOUT, LDASOUT, LAKEOUT, restarts, diag files and the FORCING links.

It keeps `score.json`, `daily.csv`, `frxst_pts_out.txt`, `model.log`, `wall.txt` and the namelists.

**Check:** `y<Y>/status` reads `done`, and `wall.txt` reads `model rc=0`.

## Hard-coded paths

- `C5=/data/elnino-ec/a/snesbitt/wrfhydro/calib5`.
- The CELEC file `/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv` (private).
- `config_ec2.sh`.
- The py3 python.
- Forcing paths in `years5.json`.
