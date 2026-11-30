# Step 10 (PARDIG calibration): Stage 1, upper Daule (DDS on natural inflow)

**Purpose:** calibrate the 10 parameter multipliers inside the upper zone (step 07) against CELEC natural inflow to
Daule-Peripa over the **PARDIG seasons 2019, 2021, 2023 and 2025** (cold start 1 Oct, scored 1 Jan – 31 May; step 08).
2017, WRF-RRI Hydro's validation season, is kept out of sample. Outside the zone, every parameter stays at the uncalibrated defaults.

**Status:** COMPLETE. Relaunched in this form on 2026-11-30 at 02:31 UTC; finished at 11:50 UTC. Best set `it010_0`,
objective 0.242 (defaults 0.433); `best_params.json` written for stage 2. See [PROGRESS.md](../../PROGRESS.md).

## Algorithm (`dds5.py`)

The search is Dynamically Dimensioned Search (Tolson & Shoemaker 2007), batch variant. In iteration *i* of *n*:
- Each parameter is perturbed with probability 1 − ln(i)/ln(n), and at least one is always perturbed.
- The step is σ = 0.2 of the range in unit space, with reflection at the bounds.
- Log-scaled parameters are perturbed in log space.

The DDS runs as follows:
- **Candidates:** K = **3** per round, generated from the current best.
- **Evaluation:** each candidate is **four** season jobs (2019, 2021, 2023, 2025), and its objective is the mean of the
  season scores. The driver takes the calibration seasons from `years5.json` (role `calib`).
- **Rounds:** **10** after iteration 0, so (2 + 10 × 3) × 4 = **128 season jobs**; at most 12 at once (`MAXJOBS = 12`,
  leaving room for the RRI calibration, step 12).
- **Launch:** `./dds_launch5.sh 10 3`.
- **Seed:** the RNG seed is 20261130.

| Multiplier | Range (× default) | Absolute range | Scale |
|---|---|---|---|
| refkdt | 0.033–1.333 | 0.1–4 (default 3) | linear |
| slope | 0–10 (capped at 1 absolute) | 0–1 (default 0.1) | linear |
| bexp | 0.4–1.9 | | linear |
| smcmax | 0.8–1.2 (capped 0.95) | | linear |
| dksat | 0.2–10 | | log |
| ovrough (OVROUGHRTFAC) | 0.2–5 | | log |
| retdep (RETDEPRTFAC) | 0.1–20 | | log |
| mann (Route_Link n) | 0.6–1.6 | | linear |
| zmax (GW bucket) | 0.2–5 | 10–250 mm (default 50) | linear |
| coeff (GW bucket) | 0.001–1 | 0.001–1 (default 1) | log |

- **Fixed:** lksatfac (1000) and expon (3) are not free.
- **Iteration 0 has two starting points:**
  - `it000_default`, with all multipliers at 1;
  - `it000_c2best`, the round-2 whole-domain best set written as multipliers on the defaults and applied in the upper zone only. Its values are refkdt 0.736, slope 7.11, bexp 1.756, smcmax 0.813, dksat 0.312, ovrough 1.43, retdep 0.66, mann 0.798, zmax 1.785 and coeff 0.107.

## Production gate (shared cluster etiquette)

The calibration shares the `node` partition with the operational Ecuador forecast chain, and it must never delay it.
1. A season is submitted only while no production job of snesbitt's is **pending** on `node`.
   - Production means `rri_ec`, `rri_post`, `mpas_post`, `mpasvec`, `mpas_clean`, `wrfdatos`, `tablero`, `ensview`, `veccycle` and any `*_pre_ec2` job.
   - Jobs held by `Dependency` or `BeginTime` do not count.
2. At most 12 `wrfh_cal5*` jobs exist at once (`MAXJOBS = 12`, shared with stage 2), which is one round of 3 × 4.
3. Nested `sbatch` calls strip every `SLURM_*` variable. Leaked memory variables break Intel MPI.
4. It never uses the `elnino-ec` partition, never touches Argentina jobs and never cancels other jobs.

If you are on another cluster, replace `production_pending()` with your own rule or `return False`.

## Run, stop, resume

```bash
cd /data/elnino-ec/a/snesbitt/wrfhydro/calib5
./dds_launch5.sh 10 3       # background driver on the LOGIN node; pid -> logs/dds.pid, log -> logs/dds.log
                             # args: n_iter K (defaults 8 3; this stage uses 10 3)
# stop submitting (running seasons finish):
kill $(cat logs/dds.pid)
# also cancel this calibration's season jobs (only these):
squeue -u $USER -h -o '%i %j' | awk '$2 ~ /^wrfh_cal5_/ {print $1}' | xargs -r scancel
# resume: same command. It replays the RNG from dds_log.csv (identical candidates) and skips seasons whose status is done.
./dds_launch5.sh 10 3
```

## Runtime

- **Per season job:** 34–41 min (2017 alone: about 36 min).
- **Per round:** 12 jobs (3 candidates × 4 seasons) that normally start together, so about 55 min.
- **Whole stage:** the 10 rounds after iteration 0 took about 9.3 h (02:31–11:50 UTC, 30 Nov 2026), more if production is busy.
- **Driver:** the driver itself is a single sleeping Python process.

*An earlier five-season version (5 seasons per evaluation, 3 candidates per round, iterations 0–2) ran 29–30 Nov 2026.
It is archived in `archive_5season_20261130/` in the live folder.*

## Outputs (live)

| File | Contents |
|---|---|
| `dds_log.csv` | iter; tag; objective; accepted; params (JSON). A round's rows appear when all 3 candidates finish |
| `best_params.json` | `{"objective", "upper": {...}, "zone", "iter"}`. Stage 2 reads it |
| `evals/<tag>/params.json`, `DOMAIN/`, `score.json`, `y<Y>/{score.json, daily.csv, model.log, status, wall.txt}` | per evaluation; `daily.csv` is private |
| `logs/dds.log`, `logs/season-<jobid>.out` | logs |

`tools/collect_scores.py` copies the scores, without any observed values, into `results/`.

## Checks while it runs

```bash
cat logs/dds.log; cat dds_log.csv
for e in evals/it*/; do echo $e $(cat $e/score.json 2>/dev/null | python -c "import json,sys;print(json.load(sys.stdin)['objective'])" 2>/dev/null); done
squeue -u $USER -o '%i %j %T %M' | grep wrfh_cal5
grep -l FAIL evals/*/y*/status          # any failed season (scores 9)
```

## Hard-coded paths

- `W=/data/elnino-ec/a/snesbitt/wrfhydro`.
- `C=$W/calib5`.
- `calib2/best_only.json`, for the iteration-0 candidate.
- The py3 python in `dds_launch5.sh`.
