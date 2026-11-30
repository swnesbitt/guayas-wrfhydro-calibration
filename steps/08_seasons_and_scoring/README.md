# Step 08: Seasons and scoring

**Purpose:** this step fixes which wet seasons calibrate, validate and test the model, and how each season is scored.

## Seasons (`years5.json`), the same as WRF-RRI Hydro (since 2026-11-30)

| Role | Seasons (scored year Y) | Run | Score window | Forcing |
|---|---|---|---|---|
| **Calibration** | **2017 only**: the WRF-RRI Hydro 2017 case | 1 Oct 2016 01Z → 31 May 2017 23Z | 1 Jan – 31 May 2017 | `pardigreg_1617` |
| Validation, RRI window | 2017 | (same run) | **La Capilla, 30 Nov 2016 – 30 May 2017**, RRI's comparison window (182 days) | (same run) |
| Validation, independent | 2018 – 2025 (8 seasons) | 1 Oct (Y−1) 01Z → 31 May Y 23Z | 1 Jan – 31 May | `pardigreg_1725` |
| Test | 2026 | 1 Oct 2025 01Z → 15 Nov 2026 23Z | 1 Jan – 15 Nov (CELEC ends 2026-11-04) | `pardigreg_1725,pardigreg_2026` |

**Why only 2017.** Steve, 2026-11-30: *"make the calibration and validation the same as RRI"*. WRF-RRI Hydro is calibrated on its 2017 case
(`RRI_2017_case/config.json`: period 2016-10-01 → 2017-05-31, eval_start 2017-01-01). It is compared with CELEC at La Capilla over
30 Nov 2016 – 30 May 2017, and both models are in-sample there.

The seasons 2018–2025 and the 2026 test are independent checks that WRF-RRI Hydro does not have. The RRI hindcast covers 2018–2025
with different rain, so it can be compared there.

**Why cold starts.** Each season is an independent cold start (step 06), so no season carries a state calibrated in another,
and validation seasons can run in parallel.

*An earlier five-season calibration (2017/2019/2021/2023/2025, iterations 0–2, 29–30 Nov 2026) was stopped and archived in
`calib5/archive_5season_20261130/`.*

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

**Evaluation objective.** The mean over the calibration seasons. Since 2026-11-30 that is the 2017 season alone. A failed season scores 9.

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
