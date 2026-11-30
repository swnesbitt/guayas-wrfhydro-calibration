# Progress log: the RRI calibration and the PARDIG calibration

Newest first. Times are UTC; keeling file times and Slurm print US Central, which is UTC−6. Numbers are KGE on daily means unless noted. To add an entry, see [UPDATE.md](UPDATE.md).

## Current status (2026-11-30 05:00Z)

**PARDIG calibration, stage 1 (upper Daule, natural inflow; 2019/2021/2023/2025): RUNNING, iteration 3 of 10.**
- Objective (lower is better): defaults 0.433; round-2 best 0.291 (current best); iteration 2 candidates 0.314, 0.302, 0.310.
- Continues on the original `pardigreg_*` forcing (below 500 m the new factor differs by under 1 %). Expected to end ~12Z.

**PARDIG calibration, stage 2 (lower Daule, La Capilla): BUILT, starts automatically** when stage 1 and the
`pardigreg22_*` forcing are both finished (step 11). Expected start ~13Z, ~10 h.

**RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was): RUNNING.**

**PARDIG factor rebuilt with the ×2.2 logistic (step 01 §5b, step 02).** Forcing job 1243998 running (2016–17 done,
2017–25 nearly done). Stage 2 and the validation runs use `pardigreg22_*`.

**Next:** stage 2 runs by itself; then validation (2017, 2018/2020/2022/2024, 2026 test) and the comparison (step 13).

**Operations:** unchanged (round 5; the tablero uses WRF-RRI Hydro).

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
