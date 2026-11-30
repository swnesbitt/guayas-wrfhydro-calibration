# Step 13: Validation, test, and comparison of the two calibrations with WRF-RRI Hydro (PLANNED)

**Purpose:** score the final parameters of each calibration on seasons its DDS never saw, then compare them with WRF-RRI Hydro.

## Plan: compare the RRI calibration and the PARDIG calibration with WRF-RRI Hydro

For the best set of each calibration (PARDIG: upper then lower zone chained with `apply_zone5`; RRI: whole domain):

1. **2017, WRF-RRI Hydro's validation season** (out of sample for both calibrations, run on `pardigreg_1617`):
   - La Capilla, 1 Jan – 31 May 2017: WRF-RRI Hydro KGE **0.549** (run R6_wrfbc_w4_c09_tide, `RRI_2017_case/report/table_2017.csv`).
   - La Capilla, 30 Nov 2016 – 30 May 2017: WRF-RRI Hydro KGE **0.655** (r 0.885, bias 1.27, NSE 0.51).
   - Natural inflow (CELEC `inflow − transfer_from_baba`): WRF-RRI Hydro KGE 0.577 on the second window.
2. **2002 and 2003, WRF-RRI Hydro's calibration seasons** (GRDC La Capilla and Vinces, Deffi's rain): her KGE 0.756/0.665
   (La Capilla) and 0.798/0.625 (Vinces). In sample for the RRI calibration, out of sample for the PARDIG calibration.
3. **Seasons 2018, 2020, 2022, 2024** and the **2026 test** on PARDIG: natural inflow, La Capilla, reservoir level and release.
4. **The parameters now in operations (round 5)** on the same seasons, as the baseline to beat before any switch of
   operations (Steve decides).

The script is `compare.py`, written with the RRI calibration and kept in its live folder (`calib6/compare.py`). Outputs:
`results/compare_options.csv` (scores only) and a KGE figure by season and target for the RRI calibration, the PARDIG
calibration, WRF-RRI Hydro and round 5.

**New code needed:** a scorer that reads `frxst_pts_out.txt` (La Capilla, link 1520) for an arbitrary window, which the stage-2
scorer can share.

## Outputs to add here when done

- `results/calib5_validation.csv`, with scores only.
- A figure of KGE by season and target for the PARDIG calibration vs WRF-RRI Hydro.
- A PROGRESS.md entry.
