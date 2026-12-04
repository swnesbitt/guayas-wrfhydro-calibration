# Step 13: Validation, test, and comparison of the two calibrations with WRF-RRI Hydro (PARDIG calibration validated 2026-12-01)

**Purpose:** score the final parameters of each calibration on seasons its DDS never saw, then compare them with WRF-RRI Hydro.


## Validation of the PARDIG calibration (`validation_dds3/`, 2026-12-01)

`validate.py` runs the stage-2 best (`it010_0`) on 2017–2026 with the dam on its rule (rri2) and with the observed
release (rri3), plus the old stage-2 best and the RRI calibration's best on the rule; `analyze.py` scores them with
WRF-RRI Hydro's hindcast alongside and draws `kge_bars.png` and `lacapilla_2017_2026.png`. Seasons in `years5_val.json`.
La Capilla Jan–May mean KGE, validation / 2026 test: rule 0.40 / 0.55, observed release 0.55 / 0.87. With the rule,
every calibration ties WRF-RRI Hydro at about 0.45 on the shared seasons: the dam rule is the bottleneck.
Numbers per season in PROGRESS.md (2026-12-01). The score tables stay on keeling (they hold observed means and maxima).

## Round 5 on the same bar (`validation_dds3/`, 2026-12-04)

`validate.py` and `analyze.py` gained two sets on the round-5 domain that operations use (`calib4/domains/full_pd_c4r5`):
`r5_rule` (rri2, flood_v3) and `r5_v4cap` (rri4, `v4cap`). Same cold start, forcing and seasons as the sets above.
La Capilla Jan–May KGE, mean of all 10 seasons: r5_v4cap **0.622**, r5_rule 0.558, it010_0_v4cap 0.540, it010_0_rule
0.472; WRF-RRI Hydro 0.469 on its 9 seasons. Round 5 + v4cap is the chosen configuration (PROGRESS.md, 2026-12-04).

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

**Script status (2026-11-30):** `compare.py` is written and tested on the RRI calibration's smoke run (copy in
[step 12](../12_rri_calibration/)); not run yet. It reads `frxst_pts_out.txt` (La Capilla = Route_Link row 1520, link 2328;
Vinces = row 1586, link 2432) and LAKEOUT through `run_val6.sh` / `extract_series.py`, and scores items 1–3 for the two best
sets, with WRF-RRI Hydro's numbers alongside (0.655 and 0.549 for 2017; her 2002–2003 KGEs). Daily means are UTC days by
default, as WRF-RRI Hydro's; `--local` gives UTC−5 days. Item 4 (round 5) is not in it yet: round 5's domain would first
need the same dry wrfinput.

```bash
cd /data/elnino-ec/a/snesbitt/wrfhydro/calib6
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I compare.py submit   # 16 runs, gated, <= 6 jobs
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I compare.py table    # -> compare/table.csv
```

## Outputs to add here when done

- `results/calib5_validation.csv`, with scores only.
- A figure of KGE by season and target for the PARDIG calibration vs WRF-RRI Hydro.
- A PROGRESS.md entry.
