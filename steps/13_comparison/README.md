# Step 13: Validation, test, and comparison of options 1 and 2 with WRF-RRI Hydro (PLANNED)

**Purpose:** score the final stage-1 + stage-2 parameters on seasons the DDS never saw, then compare with WRF-RRI Hydro.

## Plan: compare option 1 (calib6) and option 2 (calib5) with WRF-RRI Hydro

For the best set of each option (option 2: upper then lower zone chained with `apply_zone5`; option 1: whole domain):

1. **2017, WRF-RRI Hydro's validation season** (out of sample for both options, run on `pardigreg_1617`):
   - La Capilla, 1 Jan – 31 May 2017: WRF-RRI Hydro KGE **0.549** (run R6_wrfbc_w4_c09_tide, `RRI_2017_case/report/table_2017.csv`).
   - La Capilla, 30 Nov 2016 – 30 May 2017: WRF-RRI Hydro KGE **0.655** (r 0.885, bias 1.27, NSE 0.51).
   - Natural inflow (CELEC `inflow − transfer_from_baba`): WRF-RRI Hydro KGE 0.577 on the second window.
2. **2002 and 2003, WRF-RRI Hydro's calibration seasons** (GRDC La Capilla and Vinces, Deffi's rain): her KGE 0.756/0.665
   (La Capilla) and 0.798/0.625 (Vinces). In sample for option 1, out of sample for option 2.
3. **Seasons 2018, 2020, 2022, 2024** and the **2026 test** on PARDIG: natural inflow, La Capilla, reservoir level and release.
4. **Round 5 (operations)** on the same seasons, as the baseline to beat before any switch of operations (Steve decides).

The script is `calib6/compare.py` (written with option 1). Outputs: `results/compare_options.csv` (scores only) and a KGE
figure by season and target for option 1, option 2, WRF-RRI Hydro and round 5.

**New code needed:** a scorer that reads `frxst_pts_out.txt` (La Capilla, link 1520) for an arbitrary window, which the stage-2
scorer can share.

## Outputs to add here when done

- `results/calib5_validation.csv`, with scores only.
- A figure of KGE by season and target for calib5 vs WRF-RRI Hydro.
- A PROGRESS.md entry.
