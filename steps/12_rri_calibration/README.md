# Step 12: The RRI calibration (BEING BUILT)

**Purpose:** the RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was). It calibrates WRF-Hydro exactly as
WRF-RRI Hydro was calibrated, so it and the PARDIG calibration (steps 08–11) can be compared on the same validation
seasons (step 13).

## What WRF-RRI Hydro did (Deffi Putri's project, read-only on keeling)
- Parameter set `w4_c09`: wave calibration (Latin hypercube + Bayesian) on **January–May 2002 and January–May 2003**.
- Targets: GRDC daily discharge at **La Capilla (3844400)** and **Vinces (3844450)**; KGE 0.756/0.665 and 0.798/0.625.
- Rain: IMERG corrected with CHIRPS (`RRI_forcing/IMERG_RRI/rain_IMERGcorrCHIRPS_*.dat`); ET0 from ERA5-Land.
- Validation and choice of configuration: the 2017 case, La Capilla (CELEC), KGE 0.549 (1 Jan – 31 May 2017).

## Planned design
- Seasons: cold start 1 Oct 2001 → scored 1 Jan – 31 May 2002; cold start 1 Oct 2002 → scored 1 Jan – 31 May 2003.
  Same dry start (step 06) and reservoir start (S0_clim, flood_v3 + Baba as in her runs).
- Forcing: ERA5-Land met (as step 02) with RAINRATE from Deffi's rain, regridded; no PARDIG factor.
- Outputs: La Capilla (link 1520) and a Vinces point matched to GRDC 3844450 by drainage area.
- Objective: mean of 1 − KGE over the four station-years (≥ 120 valid days each).
- Parameters: the same 10 multipliers as the PARDIG calibration, over the whole domain; DDS about 10 rounds × 3 candidates × 2 seasons, ≤ 6 jobs.
- Smoke test first: 2002 with defaults (dry start, reservoir start, basin rain vs her file, KGE at both gauges).

The live folder is listed in [paths.md](../../paths.md). Commands, resources and results will be added here when the RRI
calibration is built (see PROGRESS.md).
