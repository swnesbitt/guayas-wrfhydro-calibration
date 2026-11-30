# Progress log: the RRI calibration and the PARDIG calibration

Newest first. Times are UTC; keeling file times and Slurm print US Central, which is UTC−6. Numbers are KGE on daily means unless noted. To add an entry, see [UPDATE.md](UPDATE.md).

## Current status (2026-11-30 12:15Z)

**PARDIG calibration, stage 1 (upper Daule, natural inflow; 2019/2021/2023/2025): COMPLETE at 11:50Z.**
- Objective (lower is better): defaults 0.433 → best 0.242 (`it010_0`, the last iteration). Mean natural-inflow KGE of the
  best set 0.798 (defaults 0.636).

**PARDIG calibration, stage 2 (lower Daule, La Capilla): STARTING.** The ×2.2 forcing finished (job 1244724), the
watcher built `domains/upper_best` and submitted the smoke season (job 1244838, 11:54Z). The DDS (`dds_launch5_lower.sh 10 3`)
launches automatically once the smoke season scores; expected ~12:35Z, then ~10 h.

**RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was): RUNNING, iteration 9 of 10.**
- Objective: defaults 0.938 → best 0.713 (`it006_2`, unchanged in iterations 7 and 8). Expected to end ~13Z.

**PARDIG factor ×2.2 logistic:** forcing `pardigreg22_*` complete (12,399 / 74,329 / 8,880 files).

**Next:** stage 2 runs by itself; when both calibrations are done, validation (2017, 2018/2020/2022/2024, 2026 test) and
the comparison (step 13).

**Operations:** unchanged (round 5; the tablero uses WRF-RRI Hydro).

## 2026-11-30 11:50Z: stage 1 of the PARDIG calibration finished; stage 2 smoke season running

- **What:** the stage-1 DDS (10 rounds × 3 candidates × 4 seasons after iteration 0; 128 season jobs, none failed) ended
  at 11:50Z. The watcher `after_stage1.sh` confirmed iterations 0–10 complete, built `domains/upper_best` (zone ratios
  checked: refkdt 1.1654, Coeff 0.0956 inside, no change outside) and wrote `best_params.json`, then submitted the stage-2
  smoke season (2019, lower zone at defaults on upper_best, `pardigreg22_*`), job 1244838 at 11:54Z.
- **Best objective by iteration:**

  | Iteration | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
  |---|---|---|---|---|---|---|---|---|---|---|---|
  | Best so far | 0.291 | 0.291 | 0.291 | 0.291 | 0.289 | 0.280 | 0.276 | 0.276 | 0.247 | 0.243 | **0.242** |

  Iteration 0's best was `it000_c2best` (defaults 0.433). Most of the late gain came from a lower ovrough (1.22 → 0.45 → 0.28).
- **Result** (best set `it010_0`, natural inflow to Daule-Peripa, defaults in brackets):

  | Target | Period | KGE | r | β | γ | NSE | Objective |
  |---|---|---|---|---|---|---|---|
  | Natural inflow | 1 Jan – 31 May 2019 | 0.740 (0.523) | 0.782 | 0.936 | 1.126 | 0.529 | 0.360 (0.634) |
  | Natural inflow | 1 Jan – 31 May 2021 | 0.827 (0.650) | 0.866 | 0.922 | 1.078 | 0.725 | 0.222 (0.427) |
  | Natural inflow | 1 Jan – 31 May 2023 | 0.784 (0.599) | 0.896 | 0.991 | 1.188 | 0.722 | 0.220 (0.410) |
  | Natural inflow | 1 Jan – 31 May 2025 | 0.842 (0.771) | 0.894 | 1.101 | 1.060 | 0.709 | 0.165 (0.261) |
  | **Mean** | | **0.798** (0.636) | | | | | **0.242** (0.433) |

  Variability is still a little high (γ 1.06–1.19, was 1.14–1.34) and 2019/2021 are 6–8 % low on volume.
- **Final best parameters** (multipliers, upper zone): refkdt 1.165, slope 4.18, bexp 0.724, smcmax 0.813, dksat 0.386,
  ovrough 0.275, retdep 0.548, mann 0.638, zmax 3.00, coeff 0.0956.
- **Runtime / resources:** 02:31–11:50Z (~9.3 h), rounds of 12 jobs × ~36 min, 20 ranks, 48 GB, ~55 min per round.
- **Next:** if the smoke season scores La Capilla, the watcher runs `dds_launch5_lower.sh 10 3` (~12:35Z, ~10 h);
  progress in `calib5/dds2_log.csv` and `logs/dds2.log`.
- **Files:** `calib5/best_params.json`, `calib5/domains/upper_best`, `calib5/evals2/smoke_default`; scores in
  `results/calib5_*.csv`, hydrographs in `results/hydrographs/pardig/`.

## 2026-11-30 02:56–11:05Z: ×2.2 forcing rebuild timed out, resubmitted and finished

- **Failure:** forcing job 1243998 hit its 5-hour limit at 02:56Z. It had written `pardigreg22_1617` (12,399 files) and
  74,143 of 74,329 files of `pardigreg22_1725` (186 short) and had not started 2026.
- **Watcher stop:** `after_stage1.sh` noticed the TIMEOUT at 08:57Z, found the file check failed (12,399 / 74,143 / 0) and
  stopped without launching anything, as designed. Stage 1 was unaffected (it runs on `pardigreg_*`).
- **Fix (~11:00Z):** `rescale22_job.sh` limit raised to 8 h and resubmitted as job 1244724; it resumes by skipping files
  already written. The watcher was restarted at 11:00Z pointed at job 1244724 (`FJOB` in `after_stage1.sh`; backup
  `after_stage1.sh.bak.20261130-fjob`).
- **Result:** job 1244724 COMPLETED in 38 s (11:00:23–11:01:01Z) and wrote the 186 missing 2017–25 files and all 8,880
  2026 files. The watcher confirmed 12,399 / 74,329 / 8,880 files at 11:05Z.
- **Files:** `steps/02_forcing/rescale22_job.sh` and `steps/11_pardig_stage2_lower/after_stage1.sh` re-synced.

## 2026-11-30 ~12:00Z: RRI calibration, iterations 1–8

- **What:** the DDS (`dds6.py 10 3`, started 02:55Z) has finished iterations 0–8; iteration 9 (jobs 1244761–1244766) is
  running. No season failed. `it008_0` scored badly (objective 1.240), a poor candidate, not a failure.
- **Best objective by iteration** (1 − (0.7 min + 0.3 mean) of the four KGEs):

  | Iteration | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
  |---|---|---|---|---|---|---|---|---|---|
  | Best so far | 0.938 | 0.754 | 0.754 | 0.754 | 0.754 | 0.748 | **0.713** | 0.713 | 0.713 |

  `it007_0` (0.71324) nearly tied the best; `it000_c2best` (the round-2 set) was poor here (1.615).
- **Result** (best set `it006_2`, GRDC, defaults in brackets):

  | Target | Period | KGE | r | α | β |
  |---|---|---|---|---|---|
  | La Capilla | 1 Jan – 31 May 2002 | 0.633 (0.434) | 0.735 | 1.150 | 0.796 |
  | Vinces | 1 Jan – 31 May 2002 | 0.423 (0.209) | 0.847 | 1.556 | 0.977 |
  | La Capilla | 1 Jan – 31 May 2003 | 0.238 (0.192) | 0.328 | 0.765 | 0.727 |
  | Vinces | 1 Jan – 31 May 2003 | 0.311 (−0.001) | 0.757 | 1.638 | 0.912 |

  Min KGE 0.238, mean 0.401 (WRF-RRI Hydro's `w4_c09`: 0.756/0.665 La Capilla, 0.798/0.625 Vinces). La Capilla 2003 is
  the limiting score (r 0.33, about 27 % low on volume); Vinces is too variable in both years (α 1.56–1.64).
- **Best parameters so far** (multipliers, whole domain): refkdt 1.262, slope 8.84, bexp 0.951, smcmax 0.936, dksat 0.943,
  ovrough 0.285, retdep 0.441, mann 1.518, zmax 1.963, coeff 0.860; `res_f0` fixed 0.3098.
- **Runtime / resources:** 6 season jobs per round, ~34 min each (20 ranks, 48 GB, h20); ~45–60 min per round with production gating.
- **Next:** iterations 9–10 (expected end ~13Z); then `compare.py submit` once stage 2 of the PARDIG calibration is done.
- **Files:** `calib6/dds_log.csv`, `calib6/best_params.json`, `calib6/logs/dds.log`; hydrographs in `results/hydrographs/rri/`.

## 2026-11-30 05:00Z: stage 2 of the PARDIG calibration built, auto-start armed

- **What:** stage 2 (lower Daule, dam → La Capilla) built and set to start after stage 1 (step 11). Steve: *"continue with
  wrf-hydro"*. Watcher `after_stage1.sh` running on the login node.
- **Zone:** calib3's dam → La Capilla zone minus 5 GW buckets tied with the upper zone: 4,995.8 km², 557 LSM cells,
  174 buckets, 204 links. Disjoint from the upper zone; together they are the 9,183.4 km² La Capilla basin.
- **Objective:** La Capilla directly vs CELEC (no withdrawal, as WRF-RRI Hydro was scored), (1 − KGE) + 0.3 |top-5 % − 1|,
  local daily Jan–May, mean of 2019/2021/2023/2025. Upper zone fixed at the stage-1 best; forcing `pardigreg22_*`.
- **Scorer test** (stage-1 runs, old forcing, lower zone at defaults, 2019):

  | Target | Period | KGE | r | β | γ | NSE | Objective |
  |---|---|---|---|---|---|---|---|
  | La Capilla, stage-1 defaults | 1 Jan – 31 May 2019 | 0.369 | 0.674 | 0.948 | 1.537 | −0.177 | 0.663 |
  | La Capilla, stage-1 round-2 best | 1 Jan – 31 May 2019 | 0.438 | 0.629 | 1.007 | 1.421 | −0.250 | 0.593 |

  Simulated La Capilla is too flashy (γ 1.4–1.5, peaks ~1.75× observed): the lower zone has something to fix.
- **Iteration 0:** defaults and calib4 round 5 re-expressed on the uncalibrated base.
- **Runtime / resources:** 129 season jobs (incl. 1 smoke) of ~36 min, 20 ranks, 48 GB; ~11 rounds of ~55 min.
- **Files:** `calib5/{check_zone_lower.py,zone_lower.*,years5_22.json,run_season5b.sh,score5_lower.py,dds5_lower.py,
  dds_launch5_lower.sh,stage2_prep.py,after_stage1.sh}`; all added to `sync.sh`.

## 2026-11-30 ~04:15Z: smooth PARDIG elevation factor, ×2.2 ceiling

- The regional factor used step bands (×1.27 → ×1.74 at 2,500 m). Replaced by the logistic with a ×2.2 ceiling, with the
  regional station adjustment tapered out between 1,500 and 3,000 m (step 01 §5b). Domain mean ×1.418 (was ×1.407).
- Highland check on INAMHI hourly gauges, 11 Sep – 27 Oct 2026 (no wet-season data exist): ×2.0–2.2 above 3,500 m where
  PARDIG totals are meaningful; ×2.5+ only from small totals. Steve chose ×2.2.
- Forcing rebuilt to `forcing/pardigreg22_*` (job 1243998).

## 2026-11-30 03:05Z: RRI calibration built, smoke test passed, DDS started

- **What:** the RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was) was built from her `RRI_v3_2002_2003`
  project. Forcing job 1243784, smoke-test job 1243790, DDS driver started 02:55Z. Steve: *"do 1 and 2 and compare"*.
- **Her setup, matched:** two cold starts (1 Oct 2001 and 1 Oct 2002, 00Z), scored 1 Jan – 31 May 2002 and 2003; GRDC
  La Capilla and Vinces; UTC daily means; ≥ 120 valid days; KGE 2009; objective 1 − (0.7 min + 0.3 mean) of the four KGEs;
  her four IMERG-corrected-CHIRPS rain files hour by hour; her Hanasaki reservoir (constant release from `res_f0`, no Baba,
  no evaporation) through the existing rule module, no rebuild. Free: the 10 multipliers over the whole domain; `res_f0` is
  fixed at her calibrated 0.3098.
- **Smoke test** (2002, defaults, `res_f0` 0.3098):

  | Target | Period | KGE | r | α | β |
  |---|---|---|---|---|---|
  | La Capilla (GRDC) | 1 Jan – 31 May 2002 | 0.434 | 0.624 | 1.286 | 0.688 |
  | Vinces (GRDC) | 1 Jan – 31 May 2002 | 0.209 | 0.724 | 1.738 | 0.936 |

  - Start state: soil moisture 0.0946 in all layers (the dried wrfinput); reservoir storage 1,558,684,240 m³ above the 5 %
    floor (= `res_f0` · 6 × 10⁹ m³ in her terms); release 64.14 m³/s.
  - Rain over her basin polygon: 1,747.6 mm (model) vs 1,746.9 mm (her file), Jan–May 2002.
  - The reservoir fills on 27 May 2002 and spills for 107 h (hers peaked at 96 %): the default model sends a little more
    water to the dam (264 vs 250 m³/s, Oct–May).
- **Runtime / resources:** one season = 2,030 s model time, 34.5 min per job (20 ranks, 48 GB, h20); 64 season jobs.
- **Next:** wait for the DDS (about 8 h); then run `compare.py submit` once both calibrations have finished (step 13).
- **Files:** live folder `wrfhydro/calib6/` (README.md there); scripts copied to `steps/12_rri_calibration/` and added to `sync.sh`.

## 2026-11-30 ~03:15Z: RRI calibration reservoir fraction fixed

- Steve: `res_f0` is **fixed at 0.31** (her `w4_c09` value, 0.3098; a constant release of 64.14 m³/s), not calibrated, so
  the RRI calibration and the PARDIG calibration tune the same 10 multipliers.
- The DDS had not finished any run (iteration 0 was still queued), so it was stopped and restarted from the beginning with
  `res_f0` removed from the free parameters (`dds6.py`; `./dds_launch6.sh 10 3`). Iteration 0 already used 0.3098, so no
  result changes.

## 2026-11-30 ~02:30Z: two calibrations, compared (RRI and PARDIG)

**Finding.** WRF-RRI Hydro was *not* calibrated on 2017. Its parameter set `w4_c09` comes from a wave calibration on
January–May 2002 and 2003 against GRDC La Capilla and Vinces (KGE 0.756/0.665 La Capilla, 0.798/0.625 Vinces), with IMERG
rain corrected with CHIRPS. The 2017 case (scored 1 Jan – 31 May 2017 against CELEC La Capilla, KGE 0.549) chose the
operational configuration and serves as its validation. The GRDC Vinces series ends in 2005.

**Decision.** Steve: *"do 1 and 2 and compare"*.
- **RRI calibration:** calibrate WRF-Hydro exactly as WRF-RRI Hydro was: 2002 and 2003, GRDC La Capilla + Vinces, Deffi's rain; validate on 2017.
- **PARDIG calibration:** calibrate on PARDIG seasons 2019, 2021, 2023, 2025; validate on 2017 and 2018, 2020, 2022, 2024; test 2026.

**How it was done.**
- The 2017-only PARDIG run (iteration 0 only, launched ~02:00Z) was stopped and archived in `calib5/archive_2017only_20261130/`.
- `years5.json` roles changed; `MAXJOBS` lowered to 12 so the RRI calibration can run alongside.

## 2026-11-30 ~02:00Z: calibration and validation changed to match WRF-RRI Hydro

**What changed.** Steve: *"make the calibration and validation the same as RRI."*
- **Calibration:** the 2017 season only, RRI's 2017 case (cold start 1 Oct 2016, scored 1 Jan – 31 May 2017).
  - Stage 1 (upper zone) is on natural inflow.
  - Stage 2 (lower zone) is on La Capilla.
- **Validation:**
  - RRI's comparison window: La Capilla daily, 30 Nov 2016 – 30 May 2017;
  - independent seasons 2018–2025;
  - the 2026 test.
- `years5.json`: the roles changed (2017 `calib`; 2018–2025 `valid`; 2026 `test`).

**How it was done.**
- The DDS was stopped and relaunched as 12 × 8 × 1 season.
- The five-season attempt is archived in `calib5/archive_5season_20261130/`. It was the 29–30 Nov run: iterations 0–2,
  best `it000_c2best`, objective 0.306.

## 2026-11-29 23:31Z: stage-1 DDS first launched

- **First form:** five seasons per evaluation, 8 iterations × 3 candidates. Replaced, see above.
- **Runtime:** season jobs took 34–41 min on h20 nodes, 20 ranks.

## 2026-11-29 22:55–23:31Z: smoke test, 2017 season, default parameters (step 09)

Job 1243340 used the uncalibrated `domains/base_dry`, the dry cold start, the S0_clim reservoir and the regional PARDIG.

| Target | KGE | r | β (bias) | γ (variability) | NSE | top-5 % volume | Objective |
|---|---|---|---|---|---|---|---|
| Natural inflow, 1 Jan – 31 May 2017 (150 days) | **0.566** | 0.695 | 0.986 | 1.308 | 0.129 | 0.766 | **0.504** |

**Start-state checks:**
- The rule's initial storage was 1,830,838,667 m³.
- The level at 2016-10-01 02Z was 79.478 m.
- The first LDASOUT SOIL_M was 0.0946 in all 4 layers, equal to the dried wrfinput.

**Run times:** model 2,131 s; job 36 min.

**Reading:** the volume is right, the variability is too high and the peaks are too small.

## 2026-11-29 ~22:50Z: stage 1 of the PARDIG calibration built (steps 06–08)

- **`domains/base_dry`:** SMOIS set to the wilting point on 8,267 soil cells. Before, the profile was 0.20/0.21/0.25/0.27; after, the mean is 0.0946 (range 0.047–0.138).
- **`zone_upper.npz`:**
  - 4,187.6 km² of 250 m cells, identical to the earlier reservoir-catchment mask;
  - 464 LSM cells, 113 GW buckets and 178 links, the dam reach included;
  - no overlap with the lower zone.
- **`make_run5.py`:** writes `init_storage_m3 1830838667` and no `init_hist`.
- **`score5.py`:** scores natural inflow = CELEC `inflow − transfer_from_baba` against LAKEOUT inflow.

## 2026-11-29 ~19:10–22:00Z: regional PARDIG factor and rescaled forcing (steps 01–02)

- **Station ratios:** 54 QC'd stations (30 CELEC, 24 INAMHI) with at least 365 valid days; Jan–May gauge/PARDIG ratios.
- **Kernel field:** L = 40 km, w0 = 0.1, prior ×1.18, times the elevation-band shape. F ranges from 1.12 to 2.21.
- **Leave-one-out median gauge/model:**

  | Group | Before (band only) | After |
  |---|---|---|
  | Baba | 1.25 | **1.08** |
  | Daule-Peripa | 1.06 | **0.96** |
  | INAMHI Guayaquil area | 0.98 | **1.00** |

- **Rescale** of `forcing/pardig_{1617,1725,2026}` to `pardigreg_*`, by a factor of 0.952–1.270:
  - 12,399 + 74,329 + 8,880 files;
  - job 1242802, 2 h 49 min on 16 cores.

## 2026-11-29 ~15:55Z: gauge QC (step 01)

- **Removed:** 1,743 of 111,482 station-days.

  | Rule | V1 | V2 | S1 | S2 | Y1 station-years |
  |---|---|---|---|---|---|
  | Station-days | 1 | 273 | 5 | 14 | 1,450 |

- **CELEC gauge / raw PARDIG after QC:** 1.363 overall and 1.325 Jan–May. By year it ranges from 1.24 to 1.57 (2016–2026). INAMHI is 1.19.
- **Conclusion:** band-scaled PARDIG (×1.18 in the lowlands) is still about 13 % dry inland. That is the reason for the regional factor.

## Before these calibrations (context only)

- **Build and domain:** WRF-Hydro v5.4.0 plus the rule reservoir (`v5.4.0-spatial-rri2`), and the domain, were built 2026-11-27/28 (steps 03–05).
- **Rule check:** the port matches RRI's daily loop over 5,068 CELEC days to within 2 × 10⁻⁴ m³/s and 9 × 10⁻⁶ m.
- **Operations:** run the round-5 parameters (now in operations).
