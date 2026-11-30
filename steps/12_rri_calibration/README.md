# Step 12: The RRI calibration (RUNNING since 2026-11-30 02:55Z)

**Purpose:** the RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was). It repeats the calibration that
produced WRF-RRI Hydro's parameter set `w4_c09` (same seasons, gauges, rain, reservoir and objective) with WRF-Hydro's
own parameters, so it and the PARDIG calibration (steps 08–11) can be compared on the same validation seasons (step 13).

## What Deffi did (her project on keeling, read-only)

`w4_c09` is wave 4, candidate 9 of the project `RRI_CUI/Project/Ecuador_test/RRI_v3_2002_2003`: a wave calibration
(Latin hypercube, then Bayesian optimization with expected improvement, 20 runs per wave). Its leaderboard and selection
are in `report/`. Her code is `eval_one.py`, `dds_core.py` and `config.json`. The 2001–2002 WRF-SAAG project's
`topsets.json` and the operational `ops_run.py` take the set from there.

| Item | Her setup |
|---|---|
| Seasons | Two separate cold starts (`init_flags 0 0 0 0`), not one continuous run: 1 Oct 2001 → scored 1 Jan – 31 May 2002; 1 Oct 2002 → scored 1 Jan – 31 May 2003. Spin-up and scoring period are chained through RRI restarts. |
| Rain | IMERG Final hourly × a monthly CHIRPS v3 factor per 0.1° cell (3×3 smoothed, clipped 0.5–2.5). Files: `rain_IMERGcorrCHIRPS_20011001_20011231.dat` + `_20020101_20020531.dat` for 2002, `_20021001_20021231.dat` + `_20030101_20030531.dat` for 2003. RRI text grids, 31 × 37 cells, lower-left corner −81.1° / −3.2°, mm/h, hourly from 00 UTC. RRI applies record *j* over (t<sub>j−1</sub>, t<sub>j</sub>], so each stamp is the end of its hour. |
| ET | ERA5-Land ET0 (`PET_ET0_*.txt`). |
| Targets | GRDC daily discharge, La Capilla (3844400) and Vinces (3844450), from `observations/GRDC_5stations.zip`. |
| Daily simulation | The mean of the 24 hourly values ending 01–24 UTC: UTC days. |
| Missing observations | Dropped; at least 120 valid days per station-year. |
| KGE | 2009 form: α = σ<sub>sim</sub>/σ<sub>obs</sub>, population standard deviation. |
| Objective | **score = 0.7 · min(KGE) + 0.3 · mean(KGE)** over the four station-years, maximized. The final pick among the ~50 runs within 0.03 of the best score was the one closest to the observed flashiness (Richards–Baker index). |
| Reservoir | **Hanasaki (2006) rule**, not the flood_v3 rule. The inflow comes from a separate RRI run of the catchment above the dam. Capacity C = 6.0 × 10⁹ m³, mean inflow 176 m³/s, start storage = res_f0 · C. Because c<sub>r</sub> = 1.08 ≥ 0.5, the release is a **constant** (res_f0/0.85) · 176 m³/s, with spill above C and a floor at 0.05 C. No evaporation. **No Baba transfer.** res_f0 was calibrated (0.3–1.0). |
| Parameters | 18: soil depth, kv, γ, slope roughness, ka and soil-slope factor for two zones (Vinces catchment and the rest), river roughness, res_f0, and channel width / discharge multipliers per zone. |
| Result for `w4_c09` | KGE 0.756 (La Capilla 2002), 0.798 (Vinces 2002), 0.665 (La Capilla 2003), 0.625 (Vinces 2003). Score 0.651. res_f0 = 0.3098, a release of 64.14 m³/s every day of both years, no spill. |

Flood_v3 + Baba + S0_clim is the reservoir of her later 2017 case and of operations. The comparison (step 13) therefore
validates 2017 and later with that rule, as her 2017 validation did. Steve's operational copy of her project
(`rri/code/RRI_CUI/Project/Ecuador_test`) holds only the inputs of this project, with the same values.

## How WRF-Hydro reproduces it

| Item | The RRI calibration |
|---|---|
| Seasons | The same two seasons, each a cold start at 1 Oct 00Z, run to 1 Jun 00Z. |
| Soil start | Wilting point in every layer (the dry start of step 06, the same `base_dry` domain). |
| Rain | Her four files, hour by hour (no change of timing), bilinear to the 3 km grid as the PARDIG forcing is, with the grid padded by its edge values. No gauge factor, no other scaling. Only the 1 Oct 00Z start hour has no record and is zero, as in RRI. |
| Met | ERA5-Land, exactly as step 02. Noah-MP computes ET. |
| Outputs | `frxst_pts_out.txt`, hourly. La Capilla = Route_Link row 1520 (link 2328). Vinces = row 1586 (link 2432), already a forecast point: its D8 drainage area is **4,403 km²** vs GRDC's 4,400 km². |
| Daily means, missing days, KGE | As hers: UTC days of hour-ending values, ≥ 120 valid days (all four station-years have 151 of 151), KGE 2009. |
| Objective | 1 − (0.7 · min KGE + 0.3 · mean KGE), minimized; the mean KGE is logged as well. A failed season scores 9. |
| Reservoir | Her Hanasaki rule through the existing rule module, **no rebuild**: r0 = r_min = r_max = release, b_rel = 0, no level-spill term, capacity 0.95 C, start storage S0 − 0.05 C (the module's floor at zero is her 5 % floor), Baba 0, evaporation 0. |
| Free parameters | The 10 multipliers of the PARDIG calibration over the **whole domain** (refkdt, slope, bexp, smcmax, dksat, ovrough, retdep, mann, zmax, coeff; same ranges), **not** res_f0: her reservoir fraction is **fixed at her calibrated value, res_f0 = 0.3098** (a constant release of 64.14 m³/s), so both calibrations tune the same 10 parameters (Steve, 2026-11-30). |
| Iteration 0 | Defaults (all multipliers 1) and the round-2 best set as whole-domain multipliers; both with res_f0 = 0.3098 (`w4_c09`). |
| DDS | 10 iterations × 3 candidates × 2 seasons = 6 season jobs per round, 64 season jobs in all. Same RNG seed and perturbation as the PARDIG DDS. |

## Inputs (keeling, read in place)

- Her rain: `/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/IMERG_RRI/rain_IMERGcorrCHIRPS_*.dat`.
- GRDC: `.../Ecuador_test/RRI_v3_2002_2003/observations/GRDC_5stations.zip` (private; read in place, never copied).
- ERA5-Land: `/data/elnino-ec/a/snesbitt/rri/hindcast/era5l/era5land_YYYYMM.nc` (every month from 2000-05 on).
- From the PARDIG calibration's folder, reused and not edited: the dry domain `domains/base_dry`, `apply_zone5.py`, and
  `score5.py` (its start-state check).

## Commands

```bash
C6=/data/elnino-ec/a/snesbitt/wrfhydro/calib6
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
cd $C6
sbatch make_forcing6.sh                          # -> wrfhydro/forcing/rri2002_2003 (11,666 hourly LDASIN, ~4 min)
PYTHONNOUSERSITE=1 $PY -I vinces_area.py         # drainage areas at La Capilla and Vinces
PYTHONNOUSERSITE=1 $PY -I make_zone_all.py       # zone_all.npz (whole domain)
I=/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/IMERG_RRI
PYTHONNOUSERSITE=1 $PY -I rain_check.py 2002010101 2002060100 $I/rain_IMERGcorrCHIRPS_20020101_20020531.dat
# smoke test: defaults, 2002
PYTHONNOUSERSITE=1 $PY -I -c "import sys,json,os; sys.path.insert(0,'.'); import dds6; e='smoke/default'; os.makedirs(e,exist_ok=True); \
  json.dump(dds6.DEFAULT,open(e+'/params.json','w')); dds6.apply_zone5.apply(dds6.BASE,e+'/DOMAIN',{},dds6.ZONE)"
sbatch --export=ALL,KEEP_OUTPUT=1 -J wrfh_cal6_smoke_2002 run_season6.sh $C6/smoke/default 2002
# DDS
./dds_launch6.sh 10 3                            # pid -> logs/dds.pid, log -> logs/dds.log
# stop
kill $(cat logs/dds.pid)
squeue -u snesbitt -h -o '%i %j' | awk '$2 ~ /^wrfh_cal6_/ {print $1}' | xargs -r scancel   # only these jobs
# resume: ./dds_launch6.sh 10 3   (replays the RNG from dds_log.csv; seasons already 'done' are skipped)
```

Scripts in this folder: `rri_forcing.py`, `make_forcing6.sh`, `rain_check.py`, `vinces_area.py`, `make_zone_all.py`,
`years6.json`, `make_run6.py`, `run_season6.sh`, `score6.py`, `dds6.py`, `dds_launch6.sh`, and for step 13 `compare.py`,
`run_val6.sh`, `extract_series.py`.

## Slurm resources and rules

- One season per job: partition `node`, account snesbitt-group, `--constraint=h20`, 20 MPI ranks, 48 GB, 3 h limit.
- Production first: no submission while snesbitt has a production job pending on `node` (rri_ec, rri_post, mpas_post,
  mpasvec, mpas_clean, wrfdatos, tablero, ensview, veccycle, `*_pre_ec2`; Dependency/BeginTime holds ignored).
- At most 6 `wrfh_cal6_*` jobs at once (the PARDIG calibration uses up to 12; the cap on `node` is 20).
- Nested sbatch with every SLURM_* variable stripped; never the elnino-ec partition; never other users' or Argentina jobs.

## Runtime

- Forcing: about 4 min for both periods (one job, two processes).
- One season (8 months, 20 ranks): 2,030 s model wall time; the job took 34 min 31 s with scoring.
- DDS: 11 rounds of about 40 min when the jobs start at once, so **about 8 h**, longer when `node` is busy.

## Outputs (live folder)

- `dds_log.csv` (iter;tag;objective;mean_kge;accepted;params), `best_params.json`, `logs/dds.log`.
- `evals/<tag>/{params.json, score.json, DOMAIN, y<Y>/{score.json, model.log, status, wall.txt}}`.
  Each season also writes `daily.csv` with GRDC observations; it stays on keeling and is never copied here.

## Smoke test (job 1243790, 2026-11-30; defaults, res_f0 0.3098, 2002 season)

**Checks:**
- **Dry start:** the first LDASOUT soil moisture is 0.0946 in all four layers, equal to the dried wrfinput.
- **Reservoir start:** the rule logged 1,558,684,240 m³ (= 0.3098 · 6.0 × 10⁹ − 0.05 · 6.0 × 10⁹); the release was
  64.143 m³/s from the first step.
- **Rain:** basin-mean totals over her Guayas basin polygon (32,750 km²):

  | Period | Her file | LDASIN | Ratio |
  |---|---|---|---|
  | 1 Oct – 31 Dec 2001 | 98.1 mm | 98.0 mm | 0.999 |
  | 1 Jan – 31 May 2002 | 1,746.9 mm | 1,747.6 mm | 1.000 |
  | 1 Jan – 31 May 2003 | 1,124.2 mm | 1,124.6 mm | 1.000 |

**Scores, 1 Jan – 31 May 2002 (151 days each):**

| Station | KGE | r | α | β |
|---|---|---|---|---|
| La Capilla (3844400) | **0.434** | 0.624 | 1.286 | 0.688 |
| Vinces (3844450) | **0.209** | 0.724 | 1.738 | 0.936 |
| Deffi's `w4_c09` | 0.756 / 0.798 | | | |

**What the numbers say:**
- The default model is too flashy at both gauges (α 1.29 and 1.74, simulated peaks 1.8 and 2.8 times the observed).
- La Capilla is 31 % low in volume. With the release held at 64 m³/s, the reservoir stores most of the wet season, as in her runs.
- The simulated natural inflow to the dam (264 m³/s, Oct–May) is a little above her upstream RRI run's (250 m³/s). The reservoir
  therefore reaches capacity on 27 May 2002 and spills for 107 h; hers peaked at 96 % of capacity.

## Differences from her calibration that cannot be removed

- **The model itself:** WRF-Hydro's parameters are not RRI's. Her 18 parameters (two zones) become 10 whole-domain multipliers;
  her res_f0 is held at her calibrated 0.3098 rather than re-calibrated. Her channel width / discharge multipliers have no WRF-Hydro counterpart; Manning's n multiplier stands in.
- **Reservoir inflow:** hers comes from a separate RRI run above the dam on a cut DEM. Here the dam's catchment is part of the
  same model, so the same parameters set the inflow.
- **ET:** hers is ERA5-Land ET0; here Noah-MP computes ET from ERA5-Land met.
- **Search:** DDS (64 season runs) instead of her waves of Latin hypercube and Bayesian optimization (about 160 runs). Her
  final flashiness tie-break among near-best runs is not repeated. The best objective is used.
- **Rain grid mapping:** RRI gives each model cell the value of the rain cell it falls in. Here the rain is bilinear, as the
  PARDIG forcing is. The basin totals agree to 0.1 %.
