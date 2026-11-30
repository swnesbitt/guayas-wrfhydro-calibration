# Progress log: the RRI calibration and the PARDIG calibration

Newest first. Times are UTC; keeling file times and Slurm print US Central, which is UTC−6. Numbers are KGE on daily means unless noted. To add an entry, see [UPDATE.md](UPDATE.md).

## Current status (2026-11-30 02:35Z)

- **PARDIG calibration, stage 1 (upper Daule, natural inflow), seasons 2019/2021/2023/2025: RUNNING.**
  Launched 02:31Z as `dds_launch5.sh 10 3` (10 rounds × 3 candidates × 4 seasons, at most 12 jobs). Iteration 0 is the
  defaults and the round-2 best. Expected: about 7–9 h.
- **RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was: Jan–May 2002 and 2003, GRDC La Capilla and Vinces, Deffi's rain): BEING BUILT.**
  Forcing for Oct 2001 – May 2003, the Vinces output point and a 2002 smoke test come first; then DDS (at most 6 jobs).
- **Stage 2** (PARDIG calibration, lower zone, La Capilla) and the **comparison** (step 13): not started.
- **Operations:** still on the parameters now in operations (round 5).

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
