# Step 11 (PARDIG calibration): Stage 2, lower Daule (dam → La Capilla) (COMPLETE 2026-12-01: restart with the observed release, best objective 0.449)

**Purpose:** with the upper-zone parameters fixed at the stage-1 best, calibrate the lower zone against La Capilla.
In WRF-RRI Hydro's setup this is the main model, which receives the dam release as its boundary.


## Restart with the observed release ("dds3", 2026-11-30 19:00Z → 2026-12-01 01:47Z)

The first stage-2 run (on the dam rule, below) was stopped at iteration 7 (best `it006_2`, 0.565) after the
[sensitivity tests](sensitivity/) and archived. The restart:
- runs every season on build `v5.4.0-spatial-rri3` ([build_rri3.sh](../03_model_build/build_rri3.sh)) with the rule-file
  key `release_series` = CELEC's daily release (CELEC read in place on keeling, never copied);
- widens ovrough to 0.2–15 and retdep to 0.1–50 and frees LKSATFAC (0.01–10) and the groundwater exponent (1/3–8/3) in the
  lower zone ([apply_zone5b.py](../07_zones/apply_zone5b.py));
- `run_season5c.sh` (rri3, fails if the model log lacks "PRESCRIBED release_series"), `dds5_lower2.py`,
  `dds_launch5_lower2.sh` (`./dds_launch5_lower2.sh 10 3`, jobs `wrfh_cal5M_*`, outputs `dds3_log.csv`, `evals3/`).

Best `it010_0`, objective 0.449; La Capilla KGE 2019 0.62, 2021 0.73, 2023 0.67, 2025 0.49. Validation: [step 13](../13_comparison/).

**Sensitivity tests** (`sensitivity/`, 2026-11-30): compound channel/floodplain about +0.02 KGE; the observed release
fixes timing, not flashiness; the flashiness comes from the runoff below the dam. Figure `sensitivity/hydrographs.png`;
`run_sens.sh RUN_PARENT YEAR DOMAIN BUILD CC REL`, `sens_driver.py`, `make_cc_domain.py`, `add_release_series.py`,
`summarize.py`.

## What was built

| File | What it does |
|---|---|
| `../07_zones/check_zone_lower.py` → `zone_lower.npz/.json` | The calib3 dam → La Capilla zone (v2, `zone_mask.py`) minus 5 two-cell GW buckets that are split 1:1 with the upper zone and passed the ≥ 0.5 share test in both masks. The upper zone keeps them; otherwise the chained calls would multiply their Coeff/Zmax twice. Checked disjoint from `zone_upper.npz` on all four grids. |
| `years5_22.json` | `years5.json` with the forcing changed to `pardigreg22_*` (the ×2.2 logistic factor, step 01 §5b). Same roles and windows. |
| `run_season5b.sh` | Copy of `run_season5.sh` with the seasons file as an argument; runs `score5.py` (natural inflow, kept as `score_upper.json`) and then `score5_lower.py`. |
| `score5_lower.py` | La Capilla from `frxst_pts_out.txt` (feature 2328 = Route_Link row 1520) vs CELEC `Q_lacapilla`. Local (UTC−5) daily Jan–May means, **no withdrawal fitted** (as WRF-RRI Hydro was scored). Objective (1 − KGE) + 0.3 \|top-5 % volume − 1\|. Also logs the natural-inflow metrics of the same run as a check. |
| `dds5_lower.py`, `dds_launch5_lower.sh` | Stage-2 DDS. Base `domains/upper_best`; candidates `apply_zone5.apply(upper_best, evals2/<tag>/DOMAIN, lower, zone_lower.npz, tag="params_lower.json")`. The same 10 multipliers and ranges as stage 1, 10 iterations × 3 candidates × 4 seasons (2019/2021/2023/2025). Jobs `wrfh_cal5L_*`; at most 12 `wrfh_cal5*` jobs over both stages; production first; SLURM_* stripped; never the elnino-ec partition. Own `dds2_log.csv` and `evals2/`. |
| `stage2_prep.py` | Steps for the watcher: stage-1 completeness, `domains/upper_best` + `best_params.json` {"upper"} (checked inside and outside the zone), the smoke DOMAIN, the smoke check. |
| `after_stage1.sh` | The watcher (below). |

**Iteration 0:** defaults (all 1) and calib4 round 5 expressed on the uncalibrated base. calib4 multiplied calib2's
round-2 domain, which is the base × the round-2 best (checked cell by cell), so the set is round-2 best × calib4
multiplier: refkdt 1.73, slope 1.97, bexp 1.66, smcmax 0.906, dksat 1.19, ovrough 0.392, retdep 0.522, mann 1.42,
zmax 0.620, coeff 0.084. refkdt is above the DDS range (1.333) and is evaluated as is.

## Zone

| | Lower (dam → La Capilla) | Upper (reservoir catchment) |
|---|---|---|
| 250 m routing area | 4,995.8 km² | 4,187.6 km² |
| 1 km LSM cells | 557 | 464 |
| GW buckets | 174 | 113 |
| Route_Link reaches | 204 (includes La Capilla, row 1520) | 178 (includes the dam reach, row 439) |

Shared cells, buckets and links: 0. Upper + lower = the La Capilla basin exactly (9,183.4 km²).

## Scorer test

Read-only on the stage-1 runs (old `pardigreg_*` forcing, lower zone at defaults), season 2019:

| Run | La Capilla KGE | r | β | top-5 % ratio | Objective | Natural-inflow KGE |
|---|---|---|---|---|---|---|
| stage-1 defaults | 0.369 | 0.674 | 0.948 | 1.108 | 0.663 | 0.523 (= stage-1 score) |
| stage-1 round-2 best (upper) | 0.438 | 0.629 | 1.007 | 1.104 | 0.593 | 0.691 |

## How it starts

`after_stage1.sh` runs detached on the login node. It:
1. Waits until the stage-1 driver has exited, `dds_log.csv` has iterations 0–10 complete and no `wrfh_cal5_*` job is
   left, and the `pardigreg22_*` forcing job has ended COMPLETED with 12,399 / 74,329 / 8,880 files.
2. Builds `domains/upper_best` and `best_params.json`.
3. Runs a smoke season (2019, lower defaults on upper_best, `pardigreg22_*`) and checks that La Capilla scores.
4. Runs `dds_launch5_lower.sh 10 3`.

*2026-11-30:* the first watcher stopped at 08:57Z because forcing job 1243998 timed out; it was restarted at 11:00Z
watching the resubmission, job 1244724 (`FJOB` in `after_stage1.sh`). Stage 1 and the forcing were both complete at
11:50Z; `upper_best` was built and the smoke season (job 1244838) was submitted at 11:54Z.

Any failure is logged and it stops without launching. Stop it with `kill $(cat logs/after_stage1.pid)`; once stage 2 has
started, `kill $(cat logs/dds2.pid)` and `scancel` the `wrfh_cal5L_*` jobs.

**Resources:** (2 + 10 × 3) candidates × 4 seasons + 1 smoke = 129 jobs of about 36 min, 20 ranks, 48 GB; about 11 rounds
of ~55 min, so ~10 h.

**Note:** stage 2 runs the upper zone on `pardigreg22_*` although stage 1 was fitted on `pardigreg_*`. Below 500 m the two
differ by +0.8 %; the natural-inflow check per season shows any shift.
