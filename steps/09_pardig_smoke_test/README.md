# Step 09 (PARDIG calibration): Smoke test (2017 season, default parameters)

**Purpose:** before spending about 100 season jobs on DDS, run a single season end to end with default parameters. The run
proves four things:
- the dry cold start, the S0_clim reservoir start and the regional forcing are wired correctly;
- the executable knows `init_storage_m3`;
- the score is computed against natural inflow;
- the job fits the Slurm resources.

The smoke run is now archived in `archive_5season_20261130/evals/smoke_default` in the live folder.

## Command

```bash
C5=/data/elnino-ec/a/snesbitt/wrfhydro/calib5
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
mkdir -p $C5/evals/smoke_default && echo '{}' > $C5/evals/smoke_default/params.json
PYTHONNOUSERSITE=1 $PY -I -c "import sys; sys.path.insert(0,'$C5'); import apply_zone5 as a; \
  a.apply('$C5/domains/base_dry', '$C5/evals/smoke_default/DOMAIN', {}, '$C5/zone_upper.npz')"
sbatch -J wrfh_cal5_smoke_2017 $C5/run_season5.sh $C5/evals/smoke_default 2017
```

An empty params dict means all multipliers are 1, which is the uncalibrated domain. On keeling this was job 1243340,
run on 2026-11-29.

## Result (2017 season, scored 1 Jan – 31 May 2017, daily natural inflow to Daule-Peripa)

| Metric | Value |
|---|---|
| KGE | **0.566** |
| r | 0.695 |
| bias β (sim/obs mean) | 0.986 |
| variability γ (sim/obs std) | 1.308 |
| NSE | 0.129 |
| top-5 % volume ratio | 0.766 |
| **season objective** (1 − KGE + 0.3 \|0.766 − 1\|) | **0.504** |
| model wall time (20 ranks, h20) | 2,131 s; job 36 min 03 s |

**Start-state checks:**
- The rule logged an initial storage of 1,830,838,667 m³.
- The level after the first step was 79.478 m.
- The first LDASOUT soil moisture was 0.0946 in all 4 layers, equal to the dried wrfinput.

**What the numbers say:**
- The volume is right (β ≈ 1). The regional PARDIG and the dry start do not leave the default model too wet or too dry over January–May.
- The model is too variable (γ 1.31).
- The flow peaks have the wrong timing (r 0.69).
- The largest flows are too small (top-5 % 0.77).

Those three errors are what the upper-zone parameters can fix.

The archived five-season run's `it000_default` repeated this configuration and reproduced the 2017 season exactly (KGE 0.5663,
objective 0.50384), so the runs are deterministic. 2017 is now a validation season, so this run is also the 2017 validation score of the default parameters.

**Check:** `evals/smoke_default/y2017/status` reads `done`, and `wall.txt` reads `model rc=0`.
